# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Round trip test for the deprecated fixed factor of 3 voice SRC (src_ff3_72t_ds / src_ff3_72t_us).

A 48 kHz sine is decimated to 16 kHz and interpolated back to 48 kHz by an xcore test app,
on XS2 and XS3. Both outputs must match the reference resampler (utils.ref_model) and meet
THD+N and gain limits. The spec stimuli run through the round trip and, with a 16 kHz input
file, through the upsampler on its own input, and must match the reference.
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

from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design
from utils import ref_model, stimulus

fsup = 48000
fsdown = 16000
num_phases = design.LEGACY_FF3V_NUM_PHASES
# Long enough for the AES17 THD+N method in audio_test_tools
sig_len_s = 1.0
# The saturation test only compares against the reference, so it only needs to cover
# the filter start-up and around a hundred periods of the test tone
sat_sig_len_s = 0.1
# Skip the filter start-up before measuring the output level
gain_skip_s = 0.1
# The output equals the reference within rounding, so the gain only differs from the filter
# response by rounding
gain_tol_db = 0.01
# LSB: each output is rounded once, to nearest; the margin covers the float64 reference
TOL = 0.501
# Arithmetic noise limit in dBFS: the highest measured on xsim, rounded up to a whole dB
NOISE_LIMIT = -194

# THD+N limits in dB for the (16 kHz, 48 kHz) outputs, keyed by test frequency, ~3 dB above measured.
# The 16 kHz output of a decimated pure tone is limited only by arithmetic precision;
# the 48 kHz output is limited by the ~-64 dB stopband of the filter (image rejection).
thdn_limits = {
    997: (-175, -59),
    6997: (-175, -61),
}

# Builds of the test app
all_archs = ["xs2", "xs3"]
# Length of the fs/4 part of the spec stimuli and of the sine after the recovery burst
spec_part_len = 1200


def arch_coefs(arch):
    """The ff3v table the ``arch`` build uses."""
    return design.ff3v_tables()


def gen_sig(f, vol=0.8, length_s=sig_len_s):
    time = np.arange(0, length_s, 1 / fsup)
    sig_int = (vol * np.sin(2 * np.pi * f * time) * (2**31)).astype(np.int32)
    sig_int.tofile("sig_48k.bin")
    return sig_int


def ref_ds3(sig48k, coefs):
    """Each output is computed when the last of its three input samples arrives."""
    return ref_model.resample(sig48k, coefs["flat"] / 2**30, 1, num_phases, phase=num_phases - 1)


def ref_us3(sig16k, coefs):
    """src_ff3_72t_us applies the x3 upsampling gain."""
    return ref_model.resample(sig16k, num_phases * coefs["flat"] / 2**30, num_phases)


def check_thdn(name, sig, fs, fc, limit):
    # The notch is centred on fc, so an output frequency error shows up as THD+N
    thdn, _ = THDN_and_freq(sig.astype(np.float64), fs, fund_freq=fc)
    print(f"{name} THDN: {thdn:.1f} dB")
    assert thdn < limit, f"{name}: THDN {thdn:.1f} dB is higher than the threshold of {limit} dB"


def rms(x):
    return np.sqrt(np.mean(x.astype(np.float64) ** 2))


def check_gain(name, sig_out, fs, sig_in, expected_db):
    """
    Check the output level against the input, which verifies the gain held in the Q30
    tables. The filter has ~0.7 dB passband ripple, so the expected gain is its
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
    output = subprocess.run(["xsim", str(xe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(output.stdout)
    assert output.returncode == 0
    return np.fromfile("sig_c_16k.bin", dtype=np.int32), np.fromfile("sig_c_48k.bin", dtype=np.int32)


def check_ref(c16k, c48k, sig48k, coefs):
    """The ds3 output matches the reference for the input, and the us3 output the reference
    for the ds3 output."""
    ref_model.assert_close(c16k, ref_ds3(sig48k, coefs), TOL, "16 kHz output")
    ref_model.assert_close(c48k, ref_us3(c16k, coefs), TOL, "48 kHz output")


def aligned_bursts(taps, factor):
    """
    The input that drives the downsampler sum to INT32_MAX * sum(|taps|), sign(taps) reversed
    at full scale, and its negation, starting at each of the ``factor`` input alignments and
    each surrounded by zeros.
    """
    burst = np.sign(np.asarray(taps)[::-1]).astype(np.int64) * INT32_MAX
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


def saturated(sig):
    return (sig == INT32_MAX) | (sig == INT32_MIN)


@pytest.mark.main
@pytest.mark.parametrize("test_freq", [997, 6997])
@pytest.mark.parametrize("arch", ["xs2", "xs3"])
def test_voice_ff3_xs2(test_freq, arch):
    """ Runs a sine through ds3 and back through us3 in the simulator and checks THD+N """
    file_dir = Path(__file__).parent
    xe = file_dir / "fixed_ratio_voice_test" / "bin" / f"ff3v_{arch}" / f"fixed_ratio_voice_test_ff3v_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2", dir=file_dir))
    taps = design.ff3_legacy_remez()
    coefs = arch_coefs(arch)
    lim_16k, lim_48k = thdn_limits[test_freq]
    # Expected gain at the test frequency: one pass through the filter down, two for the round trip
    filter_db = 20 * np.log10(np.abs(signal.freqz(taps, worN=[test_freq], fs=fsup)[1][0]))

    with tmp_dir(working_dir):
        sig48k = gen_sig(test_freq)
        c16k, c48k = run_c(xe)
        check_thdn("C  16k", c16k, fsdown, test_freq, lim_16k)
        check_thdn("C  48k", c48k, fsup, test_freq, lim_48k)
        check_gain("C  16k", c16k, fsdown, sig48k, filter_db)
        check_gain("C  48k", c48k, fsup, sig48k, 2 * filter_db)
        check_ref(c16k, c48k, sig48k, coefs)
        ref_model.assert_noise(c16k, ref_ds3(sig48k, coefs), NOISE_LIMIT, "16 kHz output")
        ref_model.assert_noise(c48k, ref_us3(c16k, coefs), NOISE_LIMIT, "48 kHz output")


@pytest.mark.main
@pytest.mark.parametrize("arch", all_archs)
def test_voice_ff3_xs2_us_saturation(arch):
    """
    Exercises the output saturation of src_ff3_72t_us. The filter gain at 997 Hz is ~+0.44 dB,
    so a 0.93 full scale input stays below full scale after ds3 but goes above it after us3.
    The clipped output is checked against the reference.
    """
    test_freq = 997
    vol = 0.93
    file_dir = Path(__file__).parent
    xe = file_dir / "fixed_ratio_voice_test" / "bin" / f"ff3v_{arch}" / f"fixed_ratio_voice_test_ff3v_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2_sat", dir=file_dir))
    coefs = arch_coefs(arch)

    with tmp_dir(working_dir):
        sig48k = gen_sig(test_freq, vol, sat_sig_len_s)
        ref16k = ref_ds3(sig48k, coefs)
        num_sat = np.count_nonzero(saturated(ref_us3(ref16k, coefs)))
        print(f"16 kHz peak: {np.max(np.abs(ref16k)) / 2**31:.4f} FS, 48 kHz saturated samples: {num_sat}")
        # Make sure the test signal still saturates us3, and only us3
        assert not np.any(saturated(ref16k)), "ds3 output saturated, lower the input level"
        assert num_sat > 0, "us3 output did not saturate, raise the input level"

        c16k, c48k = run_c(xe)
        check_ref(c16k, c48k, sig48k, coefs)


@pytest.mark.main
@pytest.mark.parametrize("arch", all_archs)
def test_voice_ff3_xs2_ds_saturation(arch):
    """
    Exercises the output saturation of src_ff3_72t_ds. The worst-case burst and its negation,
    at each input alignment, drive the downsampler sum beyond both rails.
    Both outputs are checked against the reference.
    """
    file_dir = Path(__file__).parent
    xe = file_dir / "fixed_ratio_voice_test" / "bin" / f"ff3v_{arch}" / f"fixed_ratio_voice_test_ff3v_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2_ds_sat", dir=file_dir))
    coefs = arch_coefs(arch)
    sig48k = aligned_bursts(coefs["flat"], num_phases)
    sig48k = sig48k[:len(sig48k) - len(sig48k) % num_phases].astype(np.int32)

    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        ref16k = ref_ds3(sig48k, coefs)
        num_max = np.count_nonzero(ref16k == INT32_MAX)
        num_min = np.count_nonzero(ref16k == INT32_MIN)
        print(f"16 kHz samples at INT32_MAX: {num_max}, at INT32_MIN: {num_min}")
        assert num_max > 0 and num_min > 0, "ds3 output did not saturate at both rails"

        c16k, c48k = run_c(xe)
        check_ref(c16k, c48k, sig48k, coefs)


@pytest.mark.main
@pytest.mark.parametrize("arch", all_archs)
def test_voice_ff3_xs2_spec_stimuli(arch):
    """The ds3 spec stimuli through ds3 and us3 match the reference: recovery from the
    burst, fs/4, idle and DC."""
    file_dir = Path(__file__).parent
    xe = file_dir / "fixed_ratio_voice_test" / "bin" / f"ff3v_{arch}" / f"fixed_ratio_voice_test_ff3v_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_xs2_spec", dir=file_dir))
    coefs = arch_coefs(arch)
    fs4 = stimulus.fs4_downsampler(num_phases, spec_part_len)
    sig48k = np.concatenate([recovery_part(coefs["flat"], fsup), stimulus.spec_suite([], fs4)])
    sig48k = sig48k[:len(sig48k) - len(sig48k) % num_phases].astype(np.int32)

    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        c16k, c48k = run_c(xe)
        check_ref(c16k, c48k, sig48k, coefs)


@pytest.mark.main
@pytest.mark.parametrize("arch", all_archs)
def test_voice_ff3_us3_spec_stimuli(arch):
    """The us3 spec stimuli as the input of us3 match the reference: each branch's burst,
    recovery, FS*[1, 1, -1, -1], idle and DC. The fs/4 part saturates the upsampler."""
    file_dir = Path(__file__).parent
    xe = file_dir / "fixed_ratio_voice_test" / "bin" / f"ff3v_{arch}" / f"fixed_ratio_voice_test_ff3v_{arch}.xe"
    working_dir = Path(tempfile.mkdtemp(prefix="test_voice_ff3_us3_spec", dir=file_dir))
    coefs = arch_coefs(arch)
    branches = [num_phases * coefs["flat"][p::num_phases] for p in range(num_phases)]
    largest = max(branches, key=lambda b: np.abs(b).sum())
    head = np.concatenate([aligned_bursts(b, 1) for b in branches] + [recovery_part(largest, fsdown)])
    fs4 = stimulus.fs4_upsampler(spec_part_len)
    sig16k = np.concatenate([head, stimulus.spec_suite([], fs4)]).astype(np.int32)

    with tmp_dir(working_dir):
        sig16k.tofile("sig_16k.bin")
        np.zeros(num_phases * len(sig16k), np.int32).tofile("sig_48k.bin")
        _, c48k = run_c(xe)
        ref_model.assert_close(c48k, ref_us3(sig16k, coefs), TOL, "48 kHz output")
    out = c48k[num_phases * len(head):num_phases * (len(head) + spec_part_len)].astype(np.int64)
    assert np.any(saturated(out)), "fs/4 did not saturate the upsampler"
