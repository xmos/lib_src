# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
from scipy import signal
import numpy as np
from pathlib import Path
import subprocess
import pytest
from thdncalculator import THDN_and_freq
from utils.src_test_utils import build_firmware_xcommon_cmake
import tempfile
import shutil
import contextlib
import os

from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design, vpu
from utils import stimulus

fsup = 48000
fsdown = 16000
# Long enough for the AES17 THD+N method in audio_test_tools: at 16 kHz this
# gives more than one 8192 sample Welch segment, and leaves plenty of signal
# after the notch filter settling time is discarded.
sig_len_s = 1.0

# THD+N limits in dB for (16 kHz, 48 kHz) outputs, keyed by (num_taps, test_freq).
# Shared by the Python reference and the C implementation, ~3 dB above measured.
# The 16 kHz output of a decimated pure tone is limited only by arithmetic
# precision (~-172..-190 dB); the 48 kHz output is limited by image rejection.
thdn_limits = {
    (96, 997): (-160, -79),
    (96, 6997): (-160, -66),
    (72, 997): (-160, -61),
    (72, 6997): (-160, -43),
}

def assert_thdn(thdn, thdn_ex):
    assert thdn < thdn_ex, f"THDN {thdn} is higher then the threshold of {thdn_ex} dB"

def gen_sig(f):
    time = np.arange(0, sig_len_s, 1/fsup)
    vol = 0.8
    sig_fl = vol * np.sin(2 * np.pi * f * time)
    sig_int = (sig_fl * (2**31)).astype(np.int32)
    print("num samples: ", len(sig_int))

    name = f"sig_{str(48) if fsup == 48000.0 else str(16)}k"
    sig_int.tofile(str(name + ".bin"))
    thdn, freq = THDN_and_freq(sig_int.astype(np.float64), 48000, fund_freq=f)
    print(f"NP 48k THDN: {thdn}, fc: {freq}")

    return sig_fl, sig_int

def conv_simple(h, x):
    acc = 0
    for p in range(len(h)):
        acc += h[p] * x[p]

    return acc

def run_py(sig48k_int, taps, fc, num_taps):

    bounds = thdn_limits[(num_taps, fc)]

    sig16k_int = np.zeros(len(sig48k_int) // 3, np.int32)
    if True:
        sig16k_int64 = np.zeros(len(sig48k_int) // 3, np.int64)
        sig16k_int64 = signal.convolve(sig48k_int.astype(np.int64), taps.astype(np.int64), "full", "direct")[:len(sig48k_int)]
        sig16k_int = (sig16k_int64[0::3] * 2 ** (-31)).astype(np.int32)
    else:
        state = np.zeros(mixed_taps.shape, np.int64)
        for i in range(len(sig16k_int)):
            state[0] = np.roll(state[0], 1)
            state[0][0] = sig48k_int[i * 3]
            acc = conv_simple(mixed_taps[0], state[0])
            state[1] = np.roll(state[1], 1)
            state[1][0] = sig48k_int[i * 3 + 1]
            acc += conv_simple(mixed_taps[1], state[1])
            state[2] = np.roll(state[2], 1)
            state[2][0] = sig48k_int[i * 3 + 2]
            acc += conv_simple(mixed_taps[2], state[2])

            sig16k_int[i] = (acc * 2 ** (-30)).astype(np.int32)

    thdn, freq = THDN_and_freq(sig16k_int.astype(np.float64), fsdown, fund_freq=fc)
    print(f"PY 16k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, bounds[0])

    sig48k_int = np.zeros(len(sig48k_int), np.int32)
    if True:
        sig48k_int64 = np.zeros(len(sig48k_int), np.int64)
        sig48k_int64[0::3] = sig16k_int.astype(np.int64)
        sig48k_int64 = signal.convolve(sig48k_int64.astype(np.int64), taps.astype(np.int64), "full", "direct")[:len(sig48k_int64)]
        sig48k_int = (sig48k_int64 * 3 * 2 ** (-31)).astype(np.int32)
    else:
        state = np.zeros(mixed_taps.shape[1], np.int64)
        for i in range(len(sig48k_int) // 3):
            state = np.roll(state, 1)
            state[0] = sig16k_int[i]
            sig48k_int[i * 3] = (conv_simple(mixed_taps[2], state) * 3 * 2 ** (-30)).astype(np.int32)
            sig48k_int[i * 3 + 1] = (conv_simple(mixed_taps[1], state) * 3 * 2 ** (-30)).astype(np.int32)
            sig48k_int[i * 3 + 2] = (conv_simple(mixed_taps[0], state) * 3 * 2 ** (-30)).astype(np.int32)

    thdn, freq = THDN_and_freq(sig48k_int.astype(np.float64), fsup, fund_freq=fc)
    print(f"PY 48k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, bounds[1])


def run_c(fc, xe_name, num_taps):

    bounds = thdn_limits[(num_taps, fc)]

    cmd = f"xsim {xe_name}"
    stdout = subprocess.check_output(cmd.split())
    #print("run msg\n", stdout)

    sig_bin = Path("sig_c_16k.bin")
    assert sig_bin.is_file(), "could not find sig_c_16k.bin"
    sig16k_int = np.fromfile(sig_bin, dtype=np.int32)

    sig_bin = Path("sig_c_48k.bin")
    assert sig_bin.is_file(), "could not find sig_c_48k.bin"
    sig48k_int = np.fromfile(sig_bin, dtype=np.int32)

    thdn, freq = THDN_and_freq(sig16k_int.astype(np.float64), fsdown, fund_freq=fc)
    print(f"C  16k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, bounds[0])


    thdn, freq = THDN_and_freq(sig48k_int.astype(np.float64), fsup, fund_freq=fc)
    print(f"C  48k THDN: {thdn}, fc: {freq}")
    assert_thdn(thdn, bounds[1])

@contextlib.contextmanager
def tmp_dir(new_dir):
    curdir = os.getcwd()
    os.chdir(new_dir)
    try:
        yield
    finally:
        os.chdir(curdir)
        shutil.rmtree(new_dir)

# <taps>t builds use the headroom coefficients, <taps>t_abs the absolute-level ones
CONFIGS = ["96t", "72t", "96t_abs", "72t_abs"]


def config_xe(config):
    return Path(__file__).parent / "vpu_ff3_test" / "bin" / config / f"vpu_ff3_test_{config}.xe"


def config_table(config):
    """The Q30 table the config's firmware uses."""
    return design.ff3_table(config.endswith("_abs"), num_taps=int(config[:2]))


@pytest.mark.parametrize("config", CONFIGS)
@pytest.mark.prepare
def test_src_vpu_ff3_prepare(config):
    print(f"Building {config}")
    build_firmware_xcommon_cmake(Path(__file__).parent / "vpu_ff3_test", config=config)


def check_bit_exact_vpu(sig48k, table, sig16k=None):
    """The C outputs match the VPU host model bit for bit; returns them.

    The upsampler input is ``sig16k`` when the test writes sig_16k.bin, otherwise the
    downsampler output.
    """
    c16k = np.fromfile("sig_c_16k.bin", dtype=np.int32)
    c48k = np.fromfile("sig_c_48k.bin", dtype=np.int32)
    np.testing.assert_array_equal(c16k, vpu.ff3_ds(coefs=table).process(sig48k),
                                  "16 kHz output differs from the VPU model")
    us_in = c16k if sig16k is None else sig16k
    np.testing.assert_array_equal(c48k, vpu.ff3_us(coefs=table).process(us_in),
                                  "48 kHz output differs from the VPU model")
    return c16k, c48k

@pytest.mark.parametrize(
    "test_freq", [
        997,
        6997]
)
@pytest.mark.parametrize("config", ["96t", "72t", "96t_abs"])
@pytest.mark.main
def test_src_vpu_ff3(test_freq, config):
    num_taps = int(config[:2])
    print(f"Test name vpu_ff3_test_{config}.xe")
    print(f"Testing {test_freq} Hz sinewave")

    file_path = Path(__file__).parent
    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_ff3", dir=file_path))

    with tmp_dir(working_dir):
        taps_int = design.to_fixed(design.ff3_kaiser(num_taps), 31)
        _, sig_int = gen_sig(test_freq)
        run_py(sig_int, taps_int, test_freq, num_taps)
        run_c(test_freq, config_xe(config), num_taps)
        check_bit_exact_vpu(sig_int, config_table(config))


def both_signs(bursts):
    return [s * np.asarray(b, dtype=np.int64) for b in bursts for s in (1, -1)]


def fit(sig, n):
    """``sig`` cut or zero-padded to ``n`` samples, as int32."""
    out = np.zeros(n, dtype=np.int64)
    out[:min(n, len(sig))] = sig[:n]
    return out.astype(np.int32)


# Low-rate samples of fs/4 input at the start of the spec stimuli
FS4_LEN = 1200


@pytest.mark.parametrize("config", CONFIGS)
@pytest.mark.main
def test_src_vpu_ff3_spec_stimuli(config):
    """fs/4, idle, DC and adversarial inputs match the VPU model, with ds and us each fed their own.

    ds gets the prototype burst at every alignment, us each branch's burst and FS*[1, 1, -1, -1].
    Set A outputs reach both clamps; Set H fs/4 outputs reach neither.
    """
    table = config_table(config)
    proto = design.prototype(table, reverse=True)
    ds_bursts = [stimulus.adversarial(proto, pad=len(proto) + shift) for shift in range(3)]
    us_bursts = [stimulus.adversarial(proto[p::3]) for p in range(3)]
    sig48k = np.concatenate([stimulus.spec_suite([], stimulus.fs4_downsampler(3, 3 * FS4_LEN))]
                            + both_signs(ds_bursts))
    sig16k = np.concatenate([stimulus.spec_suite([], stimulus.fs4_upsampler(FS4_LEN))]
                            + both_signs(us_bursts))
    n16k = max(len(sig48k) // 3 + 1, len(sig16k))
    sig48k = fit(sig48k, 3 * n16k)
    sig16k = fit(sig16k, n16k)

    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_ff3_spec", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        sig16k.tofile("sig_16k.bin")
        subprocess.check_output(["xsim", str(config_xe(config))])
        c16k, c48k = check_bit_exact_vpu(sig48k, table, sig16k)

    if config.endswith("_abs"):
        for out in (c16k, c48k):
            assert out.max() == INT32_MAX and out.min() == INT32_MIN
    else:
        settle = len(proto) // 3 + 1
        for out in (c16k[settle:FS4_LEN], c48k[3 * settle:3 * FS4_LEN]):
            assert INT32_MIN < out.min() and out.max() < INT32_MAX


@pytest.mark.parametrize("config", ["96t", "96t_abs"])
@pytest.mark.main
def test_src_vpu_ff3_recovery(config):
    """Once an adversarial burst has left the delay lines, the ds and us outputs on target equal
    the VPU model's outputs for the sine alone."""
    table = config_table(config)
    proto = design.prototype(table, reverse=True)
    branch = max(range(3), key=lambda p: np.abs(proto[p::3]).sum())
    burst48k = stimulus.adversarial(proto, pad=0)
    burst16k = stimulus.adversarial(proto[branch::3], pad=0)
    n_burst = max(-(-len(burst48k) // 3), len(burst16k))
    n_sine = 4096

    def inputs(scale):
        return (fit(stimulus.recovery(scale * fit(burst48k, 3 * n_burst), 1000, 48000, 3 * n_sine),
                    3 * (n_burst + n_sine)),
                fit(stimulus.recovery(scale * fit(burst16k, n_burst), 1000, 16000, n_sine),
                    n_burst + n_sine))

    sig48k, sig16k = inputs(1)
    sine48k, sine16k = inputs(0)
    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_ff3_rec", dir=Path(__file__).parent))
    with tmp_dir(working_dir):
        sig48k.tofile("sig_48k.bin")
        sig16k.tofile("sig_16k.bin")
        subprocess.check_output(["xsim", str(config_xe(config))])
        c16k, c48k = check_bit_exact_vpu(sig48k, table, sig16k)

    start = n_burst + len(proto) // 3 + 1
    np.testing.assert_array_equal(c16k[start:], vpu.ff3_ds(coefs=table).process(sine48k)[start:])
    np.testing.assert_array_equal(c48k[3 * start:], vpu.ff3_us(coefs=table).process(sine16k)[3 * start:])
