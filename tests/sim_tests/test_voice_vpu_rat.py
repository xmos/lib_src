# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
import numpy as np
from pathlib import Path
import subprocess
import pytest
from thdncalculator import THDN_and_freq
import tempfile
import shutil
import contextlib
import os
from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design
from utils import ref_model, stimulus

# Long enough for the AES17 THD+N method in audio_test_tools: more than one
# 8192 sample Welch segment at every rate, and plenty of signal left after the
# notch filter settling time is discarded.
sig_len_s = 1.0

# THD+N limits in dB for (32 kHz, 48 kHz) outputs, keyed by test frequency, ~3 dB above measured.
thdn_limits = {
    100: (-99, -93),
    14000: (-130, -60),
}

# (ds, us) tolerances in LSB against the reference: the largest errors measured on xsim, rounded up.
# The VPU rounds each product to Q31 before summing. The sines are keyed by test frequency.
SINE_TOL = {
    100: (6.7, 5.4),
    14000: (3.3, 4.5),
}
SPEC_TOL = (1.5, 1.2)
RECOVERY_TOL = (3.8, 6.0)
# (ds, us) arithmetic noise limits in dBFS for the sines: the highest measured on xsim, rounded up
# to a whole dB
NOISE_LIMIT = (-177, -179)


def assert_thdn(thdn, thdn_ex):
    assert thdn < thdn_ex, f"THDN {thdn} is higher then the threshold of {thdn_ex} dB"

def get_sig(frequency):
    fs = 48000
    time = np.arange(0, sig_len_s, 1/fs)
    sig_fl = 0.9 * np.sin(2 * np.pi * frequency * time)
    sig_int = (sig_fl * (2 ** 31)).astype(np.int32)
    name = f"sig_48k"
    sig_int.tofile(str(name + ".bin"))
    return sig_fl, sig_int

def xe_path():
    return Path(__file__).parent / "fixed_ratio_voice_test" / "bin" / "rat" / "fixed_ratio_voice_test_rat.xe"


def ref_ds(sig48k):
    """src_rat_2_3_96t_ds: up 2, down 3, output at the third input of each block."""
    return ref_model.resample(sig48k, design.prototype(design.rat_tables()[0]) / 2**30, 2, 3, phase=2)


def ref_us(sig32k):
    """src_rat_3_2_96t_us: up 3, down 2."""
    return ref_model.resample(sig32k, design.prototype(design.rat_tables()[1]) / 2**30, 3, 2)


def check_ref(sig48k, tol, sig32k=None):
    """The C outputs match the reference within ``tol``, (ds, us) in LSB; returns them.

    The upsampler input is ``sig32k`` when the test writes sig_32k.bin, otherwise the
    downsampler output.
    """
    c32k = np.fromfile("sig_c_32k.bin", dtype=np.int32)
    c48k = np.fromfile("sig_c_48k.bin", dtype=np.int32)
    ref_model.assert_close(c32k, ref_ds(sig48k), tol[0], "32 kHz output")
    us_in = c32k if sig32k is None else sig32k
    ref_model.assert_close(c48k, ref_us(us_in), tol[1], "48 kHz output")
    return c32k, c48k


def check_thdn(c32k, c48k, fc):
    """THD+N of the C outputs for a sine at ``fc`` is below ``thdn_limits``."""
    for out, fs, limit in zip((c32k, c48k), (32000, 48000), thdn_limits[fc]):
        thdn, freq = THDN_and_freq(out.astype(np.float64), fs, fund_freq=fc)
        print(f"C {fs} Hz THDN: {thdn}, fc: {freq}")
        assert_thdn(thdn, limit)

@contextlib.contextmanager
def tmp_dir(new_dir):
    curdir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(curdir)
        shutil.rmtree(new_dir)

@pytest.mark.parametrize(
    "test_freq", [
        100, 14000
        ]
)
@pytest.mark.main
def test_src_vpu_rat(test_freq):
    print(f"Testing {test_freq} Hz sinewave")
    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_rat", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        _, sig_int = get_sig(test_freq)
        subprocess.check_output(["xsim", str(xe_path())])
        c32k, c48k = check_ref(sig_int, SINE_TOL[test_freq])
        check_thdn(c32k, c48k, test_freq)
        ref_model.assert_noise(c32k, ref_ds(sig_int), NOISE_LIMIT[0], "32 kHz output")
        ref_model.assert_noise(c48k, ref_us(c32k), NOISE_LIMIT[1], "48 kHz output")


def both_signs(bursts):
    return [s * np.asarray(b, dtype=np.int64) for b in bursts for s in (1, -1)]


def fit(sig, n):
    """``sig`` cut or zero-padded to ``n`` samples, as int32."""
    out = np.zeros(n, dtype=np.int64)
    out[:min(n, len(sig))] = sig[:n]
    return out.astype(np.int32)


# Blocks (3 samples at 48 kHz, 2 at 32 kHz) of fs/4 input at the start of the spec stimuli, and
# the blocks after which a branch's delay line holds only the current segment
FS4_BLOCKS = 600
SETTLE_BLOCKS = design.RAT_NUM_TAPS // 6 + 1


@pytest.mark.main
def test_src_vpu_rat_spec_stimuli():
    """fs/4, idle, DC and adversarial inputs match the reference, with ds and us each fed their own.

    ds gets each branch's burst at every alignment, us each branch's burst and FS*[1, 1, -1, -1].
    The outputs reach both clamps.
    """
    ds, us = design.rat_tables()
    ds_bursts = [stimulus.adversarial(b, pad=len(b) + shift) for b in ds for shift in range(3)]
    us_bursts = [stimulus.adversarial(b, pad=len(b) + shift) for b in us for shift in range(2)]
    sig48k = np.concatenate([stimulus.spec_suite([], stimulus.fs4_downsampler(3, 3 * FS4_BLOCKS))]
                            + both_signs(ds_bursts))
    sig32k = np.concatenate([stimulus.spec_suite([], stimulus.fs4_upsampler(2 * FS4_BLOCKS))]
                            + both_signs(us_bursts))
    blocks = max(-(-len(sig48k) // 3), -(-len(sig32k) // 2))
    sig48k = fit(sig48k, 3 * blocks)
    sig32k = fit(sig32k, 2 * blocks)

    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_rat_spec", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        sig32k.tofile("sig_32k.bin")
        subprocess.check_output(["xsim", str(xe_path())])
        c32k, c48k = check_ref(sig48k, SPEC_TOL, sig32k)

    for out in (c32k, c48k):
        assert out.max() == INT32_MAX and out.min() == INT32_MIN


@pytest.mark.main
def test_src_vpu_rat_recovery():
    """Once an adversarial burst has left the delay lines, the ds and us outputs on target equal
    the reference for the sine alone."""
    ds, us = design.rat_tables()
    burst48k = stimulus.adversarial(max(ds, key=lambda b: np.abs(b).sum()), pad=0)
    burst32k = stimulus.adversarial(max(us, key=lambda b: np.abs(b).sum()), pad=0)
    n_burst = max(-(-len(burst48k) // 3), -(-len(burst32k) // 2))
    n_sine = 2048

    def inputs(scale):
        return (fit(stimulus.recovery(scale * fit(burst48k, 3 * n_burst), 1000, 48000, 3 * n_sine),
                    3 * (n_burst + n_sine)),
                fit(stimulus.recovery(scale * fit(burst32k, 2 * n_burst), 1000, 32000, 2 * n_sine),
                    2 * (n_burst + n_sine)))

    sig48k, sig32k = inputs(1)
    sine48k, sine32k = inputs(0)
    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_rat_rec", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        sig32k.tofile("sig_32k.bin")
        subprocess.check_output(["xsim", str(xe_path())])
        c32k, c48k = check_ref(sig48k, RECOVERY_TOL, sig32k)

    start = n_burst + SETTLE_BLOCKS
    ref_model.assert_close(c32k[2 * start:], ref_ds(sine48k)[2 * start:], RECOVERY_TOL[0],
                           "32 kHz after the burst")
    ref_model.assert_close(c48k[3 * start:], ref_us(sine32k)[3 * start:], RECOVERY_TOL[1],
                           "48 kHz after the burst")
