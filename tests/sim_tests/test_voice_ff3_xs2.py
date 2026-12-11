# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Round trip test for the deprecated fixed factor of 3 voice SRC (src_ds3_voice / src_us3_voice).

A 48 kHz sine is decimated to 16 kHz and interpolated back to 48 kHz by an xcore test app.
Both outputs must match the exact reference (utils.spec_ref) bit for bit and meet THD+N and
gain limits. The spec stimuli run through the round trip and, with a 16 kHz input file,
through the upsampler alone, on XS2 and XS3 with both coefficient sets.
"""
from pathlib import Path
import subprocess
import tempfile
import shutil
import contextlib
import os

import numpy as np
from scipy import signal
import pytest
from thdncalculator import THDN_and_freq
from utils.src_test_utils import build_firmware_xcommon_cmake

from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design
from utils import spec_ref, stimulus

fsup = 48000
fsdown = 16000
# Long enough for the AES17 THD+N method in audio_test_tools
sig_len_s = 1.0
# The saturation test only compares against the exact reference, so it only needs to cover
# the filter start-up and around a hundred periods of the test tone
sat_sig_len_s = 0.1
# Skip the filter start-up before measuring the output level
gain_skip_s = 0.1
# The C output is bit-exact, so the gain only differs from the filter response by rounding
gain_tol_db = 0.01

# THD+N limits in dB for the (16 kHz, 48 kHz) outputs, keyed by test frequency, ~3 dB above the
# values measured with the headroom coefficients (-188.2/-62.3 dB at 997 Hz, -190.3/-64.4 dB at 6997 Hz).
# The C output matches the reference bit for bit, so the same limits apply to both.
# The 16 kHz output of a decimated pure tone is limited only by arithmetic precision;
# the 48 kHz output is limited by the ~-64 dB stopband of the filter (image rejection).
thdn_limits = {
    997: (-185, -59),
    6997: (-187, -61),
}
# Builds of the test app: XS2 and XS3, headroom and (_abs) absolute-level coefficients
spec_archs = ["xs2", "xs2_abs", "xs3", "xs3_abs"]
# Length of the fs/4 part of the spec stimuli and of the sine after the recovery burst
spec_part_len = 1200


def gen_sig(f, vol=0.8, length_s=sig_len_s):
    time = np.arange(0, length_s, 1 / fsup)
    sig_int = (vol * np.sin(2 * np.pi * f * time) * (2**31)).astype(np.int32)
    sig_int.tofile("sig_48k.bin")
    return sig_int


def check_thdn(name, sig, fs, fc, limit):
    # The notch is centred on fc, so an output frequency error shows up as THD+N
    thdn, _ = THDN_and_freq(sig.astype(np.float64), fs, fund_freq=fc)
    print(f"{name} THDN: {thdn:.1f} dB")
    assert thdn < limit, f"{name}: THDN {thdn:.1f} dB is higher than the threshold of {limit} dB"


def rms(x):
    return np.sqrt(np.mean(x.astype(np.float64) ** 2))


def check_gain(name, sig_out, fs, sig_in, expected_db):
    """
    Check the output level against the input, which verifies the coefficient gain and the
    upsampling gain. The filter has ~0.7 dB passband ripple, so the expected gain is its
    response at the test frequency rather than 0 dB.
    """
    gain_db = 20 * np.log10(rms(sig_out[int(fs * gain_skip_s):]) / rms(sig_in[int(fsup * gain_skip_s):]))
    print(f"{name} gain: {gain_db:.4f} dB, expected: {expected_db:.4f} dB")
    assert abs(gain_db - expected_db) < gain_tol_db, \
        f"{name}: gain {gain_db:.4f} dB differs from the expected {expected_db:.4f} dB by more than {gain_tol_db} dB"


@contextlib.contextmanager
def tmp_dir(new_dir):
    curdir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(curdir)
        shutil.rmtree(new_dir)


def run_c(xe):
    """Run the test app; the 16 kHz output is None when the app ran the upsampler alone."""
    output = subprocess.run(["xsim", str(xe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(output.stdout)
    assert output.returncode == 0
    c16k = np.fromfile("sig_c_16k.bin", dtype=np.int32) if os.path.exists("sig_c_16k.bin") else None
    return c16k, np.fromfile("sig_c_48k.bin", dtype=np.int32)


def aligned_bursts(taps, factor):
    """The adversarial burst for ``taps`` and its negation, starting at each of the ``factor``
    input alignments, each surrounded by zeros."""
    burst = stimulus.adversarial(taps, pad=0)
    parts, n = [], 0
    for shift in range(factor):
        for sign in (1, -1):
            lead = len(taps) + (shift - n - len(taps)) % factor
            parts.append(np.concatenate([np.zeros(lead, np.int64), sign * burst,
                                         np.zeros(len(taps), np.int64)]))
            n += len(parts[-1])
    return np.concatenate(parts)


def recovery_part(taps, fs):
    """The adversarial burst followed by a -6 dBFS 1 kHz sine (saturation recovery)."""
    return stimulus.recovery(stimulus.adversarial(taps), 1000, fs, spec_part_len)


def check_bit_exact(c16k, c48k, py16k, py48k):
    np.testing.assert_array_equal(c16k, py16k, "16 kHz C output does not match the reference")
    np.testing.assert_array_equal(c48k, py48k, "48 kHz C output does not match the reference")


@pytest.mark.prepare
def test_voice_ff3_xs2_prepare():
    """ Build firmware """
    build_firmware_xcommon_cmake(Path(__file__).parent / "ff3_voice_test")


@pytest.mark.main
@pytest.mark.parametrize("test_freq", [997, 6997])
@pytest.mark.parametrize("arch", ["xs2"])
def test_voice_ff3_xs2(test_freq, arch):
    """ Runs a sine through ds3 and back through us3 in the simulator and checks THD+N """
    file_dir = Path(__file__).parent
    xe = file_dir / "ff3_voice_test" / "bin" / arch / f"ff3_voice_test_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2", dir=file_dir))
    taps = design.ff3_legacy_remez()
    # The default build uses the headroom coefficients
    gain = design.headroom_gain(taps)
    coefs = design.ff3v_tables(absolute=False)
    lim_16k, lim_48k = thdn_limits[test_freq]
    # Expected gain at the test frequency: one pass through the filter down, two for the round trip
    filter_db = 20 * np.log10(np.abs(signal.freqz(taps, worN=[test_freq], fs=fsup)[1][0]) * gain)

    with tmp_dir(working_dir):
        sig48k = gen_sig(test_freq)

        py16k = spec_ref.ds3_voice(sig48k, coefs)
        py48k = spec_ref.us3_voice(py16k, coefs)
        check_thdn("PY 16k", py16k, fsdown, test_freq, lim_16k)
        check_thdn("PY 48k", py48k, fsup, test_freq, lim_48k)
        check_gain("PY 16k", py16k, fsdown, sig48k, filter_db)
        check_gain("PY 48k", py48k, fsup, sig48k, 2 * filter_db)

        c16k, c48k = run_c(xe)
        check_thdn("C  16k", c16k, fsdown, test_freq, lim_16k)
        check_thdn("C  48k", c48k, fsup, test_freq, lim_48k)
        check_gain("C  16k", c16k, fsdown, sig48k, filter_db)
        check_gain("C  48k", c48k, fsup, sig48k, 2 * filter_db)

        check_bit_exact(c16k, c48k, py16k, py48k)


@pytest.mark.main
@pytest.mark.parametrize("arch", ["xs2_abs", "xs3_abs"])
def test_voice_ff3_xs2_us_saturation(arch):
    """
    Exercises the output saturation of src_us3_voice with the absolute-level coefficients.
    The filter gain at 997 Hz is ~+0.44 dB, so a 0.93 full scale input stays below full scale
    after ds3 but goes above it after us3. The clipped output is only checked against the
    exact reference.
    """
    test_freq = 997
    vol = 0.93
    file_dir = Path(__file__).parent
    xe = file_dir / "ff3_voice_test" / "bin" / arch / f"ff3_voice_test_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2_sat", dir=file_dir))
    coefs = design.ff3v_tables(absolute=True)

    with tmp_dir(working_dir):
        sig48k = gen_sig(test_freq, vol, sat_sig_len_s)

        py16k = spec_ref.ds3_voice(sig48k, coefs)
        py48k = spec_ref.us3_voice(py16k, coefs)
        num_sat = np.count_nonzero((py48k == INT32_MAX) | (py48k == INT32_MIN))
        print(f"16 kHz peak: {np.max(np.abs(py16k)) / 2**31:.4f} FS, "
              f"48 kHz saturated samples: {num_sat}")
        # Make sure the test signal still saturates us3, and only us3
        assert np.max(np.abs(py16k)) < INT32_MAX, "ds3 output saturated, lower the input level"
        assert num_sat > 0, "us3 output did not saturate, raise the input level"

        c16k, c48k = run_c(xe)
        check_bit_exact(c16k, c48k, py16k, py48k)


@pytest.mark.main
@pytest.mark.parametrize("arch", spec_archs)
def test_voice_ff3_xs2_spec_stimuli(arch):
    """The ds3 spec stimuli through ds3 and us3 match the exact reference: the burst at every
    input alignment, recovery, fs/4, idle and DC."""
    file_dir = Path(__file__).parent
    xe = file_dir / "ff3_voice_test" / "bin" / arch / f"ff3_voice_test_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2_spec", dir=file_dir))
    coefs = design.ff3v_tables(arch.endswith("_abs"))
    taps = coefs["ds_flat"]
    fs4 = stimulus.fs4_downsampler(3, spec_part_len)
    sig48k = np.concatenate([aligned_bursts(taps, 3), recovery_part(taps, fsup),
                             stimulus.spec_suite([], fs4)])
    sig48k = sig48k[:len(sig48k) - len(sig48k) % 3].astype(np.int32)

    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        py16k = spec_ref.ds3_voice(sig48k, coefs)
        py48k = spec_ref.us3_voice(py16k, coefs)
        c16k, c48k = run_c(xe)
        check_bit_exact(c16k, c48k, py16k, py48k)


@pytest.mark.main
@pytest.mark.parametrize("arch", spec_archs)
def test_voice_ff3_us3_spec_stimuli(arch):
    """The us3 spec stimuli through us3 alone match the exact reference: each branch's burst,
    recovery, FS*[1, 1, -1, -1], idle and DC. The fs/4 part saturates with the absolute-level
    coefficients and settles below full scale with the headroom coefficients."""
    file_dir = Path(__file__).parent
    xe = file_dir / "ff3_voice_test" / "bin" / arch / f"ff3_voice_test_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_us3_spec", dir=file_dir))
    coefs = design.ff3v_tables(arch.endswith("_abs"))
    branches = [coefs["us_flat"][p::3] for p in range(3)]
    largest = max(branches, key=lambda b: np.abs(b).sum())
    head = np.concatenate([aligned_bursts(b, 1) for b in branches] + [recovery_part(largest, fsdown)])
    fs4 = stimulus.fs4_upsampler(spec_part_len)
    sig16k = np.concatenate([head, stimulus.spec_suite([], fs4)]).astype(np.int32)

    with tmp_dir(working_dir):
        sig16k.tofile("sig_16k.bin")
        py48k = spec_ref.us3_voice(sig16k, coefs)
        c16k, c48k = run_c(xe)
        assert c16k is None, "the test app did not run the upsampler alone"
        np.testing.assert_array_equal(c48k, py48k, "48 kHz C output does not match the reference")

    out = c48k[3 * len(head):3 * (len(head) + spec_part_len)].astype(np.int64)
    if arch.endswith("_abs"):
        assert np.any((out == INT32_MAX) | (out == INT32_MIN)), "fs/4 did not saturate the upsampler"
    else:
        assert np.abs(out[len(out) // 2:]).max() < INT32_MAX, "fs/4 saturated the headroom upsampler"
