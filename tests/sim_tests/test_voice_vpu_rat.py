# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
from scipy import signal
import numpy as np
from pathlib import Path
import subprocess
import pytest
import soundfile as sf
from thdncalculator import THDN_and_freq
from utils.src_test_utils import build_firmware_xcommon_cmake
import tempfile
import shutil
import contextlib
import os
from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design, vpu
from utils import stimulus

# Long enough for the AES17 THD+N method in audio_test_tools: more than one
# 8192 sample Welch segment at every rate, and plenty of signal left after the
# notch filter settling time is discarded.
sig_len_s = 1.0

# THD+N limits in dB for (32 kHz, 48 kHz) outputs, keyed by test frequency.
# Shared by the Python reference and the C implementation, ~3 dB above measured.
thdn_limits = {
    100: (-99, -93),
    14000: (-130, -60),
}

def assert_thdn(thdn, thdn_ex):
    assert thdn < thdn_ex, f"THDN {thdn} is higher then the threshold of {thdn_ex} dB"

def get_sig(frequency):
    fs = 48000
    time = np.arange(0, sig_len_s, 1/fs)
    #print(len(time))
    sig_fl = 0.9 * np.sin(2 * np.pi * frequency * time)
    #sig_fl = 0.9 * signal.sawtooth(2 * np.pi * frequency * time)
    sig_int = (sig_fl * (2 ** 31)).astype(np.int32)
    name = f"sig_48k"
    sig_int.tofile(str(name + ".bin"))
    thdn, freq = THDN_and_freq(sig_int.astype(np.float64), fs, fund_freq=frequency)
    #print(f"NP 48k THDN: {thdn}, fc: {freq}")

    return sig_fl, sig_int

def conv_simple(h, x):
    acc = 0
    for p in range(len(h)):
        acc += h[p] * x[p]

    return acc

def upsample(sig32k_fl, orig_taps, poly_taps, fc_ex):
    fact_up = 3
    fact_down = 2
    sig48k = np.zeros(len(sig32k_fl) * fact_up // fact_down)

    if True:
        buff = np.zeros(len(sig32k_fl) * fact_up)
        buff[0::fact_up] = sig32k_fl
        buff = signal.convolve(buff, orig_taps, "full", "direct")[:len(buff)] * fact_up
        sig48k = buff[0::fact_down]
    else:
        state = np.zeros(32)
        for i in range(len(sig32k_fl) // 2):
            state = np.roll(state, 1)
            state[0] = sig32k_fl[i * 2]
            sig48k[i * 3] = conv_simple(poly_taps[0], state) * fact_up
            sig48k[i * 3 + 1] = conv_simple(poly_taps[2], state) * fact_up
            state = np.roll(state, 1)
            state[0] = sig32k_fl[i * 2 + 1]
            sig48k[i * 3 + 2] = conv_simple(poly_taps[1], state) * fact_up

    thdn, freq = THDN_and_freq(sig48k.astype(np.float64), 48000, fund_freq=fc_ex)
    print(f"PY 48k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, thdn_limits[fc_ex][1])
    return sig48k

def downsample(sig48k_fl, orig_taps, poly_taps, fc_ex):
    fact_up = 2
    fact_down = 3
    sig32k = np.zeros(len(sig48k_fl) * fact_up // fact_down)

    if True:
        buff = np.zeros(len(sig48k_fl) * fact_up)
        buff[0::2] = sig48k_fl
        buff = signal.convolve(buff, orig_taps, "full", "direct")[:len(buff)] * fact_up
        sig32k = buff[0::3]
    else:
        state = np.zeros(48)
        for i in range(len(sig48k_fl) // 3):
            state = np.roll(state, 2)
            state[0] = sig48k_fl[i * 3 + 1]
            state[1] = sig48k_fl[i * 3]
            sig32k[i * 2] = conv_simple(poly_taps[0], state) * fact_up
            state = np.roll(state, 1)
            state[0] = sig48k_fl[i * 3 + 2]
            sig32k[i * 2 + 1] = conv_simple(poly_taps[1], state) * fact_up

    thdn, freq = THDN_and_freq(sig32k.astype(np.float64), 32000, fund_freq=fc_ex)
    print(f"PY 32k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, thdn_limits[fc_ex][0])
    return sig32k

def build_c():
    # The app uses the coefficient tables committed in lib_src
    build_firmware_xcommon_cmake(Path(__file__).parent / "vpu_rat_test")

def xe_path(config):
    return Path(__file__).parent / "vpu_rat_test" / "bin" / config / f"vpu_rat_test_{config}.xe"


def check_bit_exact_vpu(sig48k, absolute=False, sig32k=None):
    """The C outputs match the VPU host model bit for bit; returns them.

    The upsampler input is ``sig32k`` when the test writes sig_32k.bin, otherwise the
    downsampler output.
    """
    ds, us = design.rat_tables(absolute)
    c32k = np.fromfile("sig_c_32k.bin", dtype=np.int32)
    c48k = np.fromfile("sig_c_48k.bin", dtype=np.int32)
    np.testing.assert_array_equal(c32k, vpu.rat_2_3_ds(coefs=ds).process(sig48k),
                                  "32 kHz output differs from the VPU model")
    us_in = c32k if sig32k is None else sig32k
    np.testing.assert_array_equal(c48k, vpu.rat_3_2_us(coefs=us).process(us_in),
                                  "48 kHz output differs from the VPU model")
    return c32k, c48k


def run_c(fc_ex, config):
    xe = xe_path(config)
    app = f"xsim {xe}"
    subprocess.check_output(app.split())
    #print("run msg\n", stdout)

    sig_bin = Path("sig_c_32k.bin")
    assert sig_bin.is_file(), "could not find output bin"
    sig32k_int = np.fromfile(sig_bin, dtype=np.int32)

    sf.write("sig_c_32k.wav", sig32k_int, 32000, "PCM_32")
    thdn, freq = THDN_and_freq(sig32k_int.astype(np.float64), 32000, fund_freq=fc_ex)
    print(f"C 32k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, thdn_limits[fc_ex][0])

    sig_bin = Path("sig_c_48k.bin")
    assert sig_bin.is_file(), "could not find output bin"
    sig48k_int = np.fromfile(sig_bin, dtype=np.int32)

    sf.write("sig_c_48k.wav", sig48k_int, 48000, "PCM_32")
    thdn, freq = THDN_and_freq(sig48k_int.astype(np.float64), 48000, fund_freq=fc_ex)
    print(f"C 48k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, thdn_limits[fc_ex][1])

@contextlib.contextmanager
def tmp_dir(new_dir):
    curdir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(curdir)
        shutil.rmtree(new_dir)

@pytest.mark.prepare
def test_src_vpu_rat_prepare():
    print(f"Preparing rat test")
    build_c()


@pytest.mark.parametrize(
    "test_freq", [
        100, 14000
        ]
)
@pytest.mark.parametrize("config", ["hr", "abs"])
@pytest.mark.main
def test_src_vpu_rat(test_freq, config):
    print(f"Testing {test_freq} Hz sinewave")
    total_num_taps = 8 * 2 * 3 * 2 # 8 for vpu, 2 and 3 for ds and us phases adds up to 96 taps
    taps = design.rat_kaiser(total_num_taps)
    poly_ds = design.polyphase(taps, design.RAT_NUM_PHASES_DS)
    poly_us = design.polyphase(taps, design.RAT_NUM_PHASES_US)

    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_rat", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        sig_fl, sig_int = get_sig(test_freq)
        sig32k = downsample(sig_fl, taps, poly_ds, test_freq)
        upsample(sig32k, taps, poly_us, test_freq)
        run_c(test_freq, config)
        check_bit_exact_vpu(sig_int, config == "abs")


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


@pytest.mark.parametrize("config", ["hr", "abs"])
@pytest.mark.main
def test_src_vpu_rat_spec_stimuli(config):
    """fs/4, idle, DC and adversarial inputs match the VPU model, with ds and us each fed their own.

    ds gets each branch's burst at every alignment, us each branch's burst and FS*[1, 1, -1, -1].
    Set A outputs reach both clamps; Set H fs/4 outputs reach neither.
    """
    absolute = config == "abs"
    ds, us = design.rat_tables(absolute)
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
        subprocess.check_output(["xsim", str(xe_path(config))])
        c32k, c48k = check_bit_exact_vpu(sig48k, absolute, sig32k)

    if absolute:
        for out in (c32k, c48k):
            assert out.max() == INT32_MAX and out.min() == INT32_MIN
    else:
        for out in (c32k[2 * SETTLE_BLOCKS:2 * FS4_BLOCKS], c48k[3 * SETTLE_BLOCKS:3 * FS4_BLOCKS]):
            assert INT32_MIN < out.min() and out.max() < INT32_MAX


@pytest.mark.parametrize("config", ["hr", "abs"])
@pytest.mark.main
def test_src_vpu_rat_recovery(config):
    """Once an adversarial burst has left the delay lines, the ds and us outputs on target equal
    the VPU model's outputs for the sine alone."""
    absolute = config == "abs"
    ds, us = design.rat_tables(absolute)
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
        subprocess.check_output(["xsim", str(xe_path(config))])
        c32k, c48k = check_bit_exact_vpu(sig48k, absolute, sig32k)

    start = n_burst + SETTLE_BLOCKS
    np.testing.assert_array_equal(c32k[2 * start:], vpu.rat_2_3_ds(coefs=ds).process(sine48k)[2 * start:])
    np.testing.assert_array_equal(c48k[3 * start:], vpu.rat_3_2_us(coefs=us).process(sine32k)[3 * start:])
