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

fsup = 48000
fsdown = 16000
# Long enough for the AES17 THD+N method in audio_test_tools: at 16 kHz this
# gives more than one 8192 sample Welch segment, and leaves plenty of signal
# after the notch filter settling time is discarded.
sig_len_s = 1.0

# THD+N limits in dB for (16 kHz, 48 kHz) outputs, keyed by (num_taps, test_freq), ~3 dB above
# measured. The 16 kHz output of a decimated pure tone is limited only by arithmetic precision
# (~-172..-190 dB); the 48 kHz output is limited by image rejection.
thdn_limits = {
    (96, 997): (-160, -79),
    (96, 6997): (-160, -66),
    (72, 997): (-160, -61),
    (72, 6997): (-160, -43),
}

# (ds, us) tolerances in LSB against the reference: the largest errors measured on xsim, rounded up.
# The VPU rounds each product to Q31 before summing. The sines are keyed by (num_taps, test_freq).
SINE_TOL = {
    (96, 997): (12.1, 21.0),
    (96, 6997): (11.5, 18.7),
    (72, 997): (9.3, 16.8),
    (72, 6997): (10.9, 17.7),
}
SPEC_TOL = (1.2, 1.3)
RECOVERY_TOL = (5.2, 9.4)
# (ds, us) arithmetic noise limits in dBFS for the sines, by num_taps: the highest measured on xsim,
# rounded up to a whole dB. The us gain of 3 also multiplies the rounding errors.
NOISE_LIMIT = {96: (-174, -169), 72: (-175, -170)}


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
    return sig_fl, sig_int


def check_thdn(c16k, c48k, fc, num_taps):
    """THD+N of the C outputs for a sine at ``fc`` is below ``thdn_limits``."""
    for name, out, fs, limit in zip(("16k", "48k"), (c16k, c48k), (fsdown, fsup),
                                    thdn_limits[(num_taps, fc)]):
        thdn, freq = THDN_and_freq(out.astype(np.float64), fs, fund_freq=fc)
        print(f"C  {name} THDN: {thdn}, fc: {freq}")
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

# Builds of the test app, by number of taps
CONFIGS = ["96t", "72t"]


def config_xe(config):
    return (Path(__file__).parent / "fixed_ratio_voice_test" / "bin" / f"ff3_{config}"
            / f"fixed_ratio_voice_test_ff3_{config}.xe")


def config_proto(config):
    """Natural-order Q30 prototype of the table the config's firmware uses."""
    return design.prototype(design.ff3_table(num_taps=int(config[:2])), reverse=True)


def ref_ds(sig48k, proto):
    """Each output is computed when the last of its three input samples arrives."""
    return ref_model.resample(sig48k, proto / 2**30, 1, 3, phase=2)


def ref_us(sig16k, proto):
    """The wrapper applies the x3 upsampling gain."""
    return ref_model.resample(sig16k, 3 * proto / 2**30, 3)


def check_ref(sig48k, proto, tol, sig16k=None):
    """The C outputs match the reference within ``tol``, (ds, us) in LSB; returns them.

    The upsampler input is ``sig16k`` when the test writes sig_16k.bin, otherwise the
    downsampler output.
    """
    c16k = np.fromfile("sig_c_16k.bin", dtype=np.int32)
    c48k = np.fromfile("sig_c_48k.bin", dtype=np.int32)
    ref_model.assert_close(c16k, ref_ds(sig48k, proto), tol[0], "16 kHz output")
    us_in = c16k if sig16k is None else sig16k
    ref_model.assert_close(c48k, ref_us(us_in, proto), tol[1], "48 kHz output")
    return c16k, c48k


@pytest.mark.parametrize(
    "test_freq", [
        997,
        6997]
)
@pytest.mark.parametrize("config", CONFIGS)
@pytest.mark.main
def test_src_vpu_ff3(test_freq, config):
    num_taps = int(config[:2])
    print(f"Test name fixed_ratio_voice_test_ff3_{config}.xe")
    print(f"Testing {test_freq} Hz sinewave")

    file_path = Path(__file__).parent
    working_dir = Path(tempfile.mkdtemp(prefix="test_src_vpu_ff3", dir=file_path))

    with tmp_dir(working_dir):
        _, sig_int = gen_sig(test_freq)
        subprocess.check_output(["xsim", str(config_xe(config))])
        c16k, c48k = check_ref(sig_int, config_proto(config), SINE_TOL[(num_taps, test_freq)])
        check_thdn(c16k, c48k, test_freq, num_taps)
        ds_limit, us_limit = NOISE_LIMIT[num_taps]
        ref_model.assert_noise(c16k, ref_ds(sig_int, config_proto(config)), ds_limit, "16 kHz output")
        ref_model.assert_noise(c48k, ref_us(c16k, config_proto(config)), us_limit, "48 kHz output")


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
    """fs/4, idle, DC and adversarial inputs match the reference, with ds and us each fed their own.

    ds gets the prototype burst at every alignment, us each branch's burst and FS*[1, 1, -1, -1].
    The outputs reach both clamps.
    """
    proto = config_proto(config)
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
        c16k, c48k = check_ref(sig48k, proto, SPEC_TOL, sig16k)

    for out in (c16k, c48k):
        assert out.max() == INT32_MAX and out.min() == INT32_MIN


@pytest.mark.parametrize("config", ["96t"])
@pytest.mark.main
def test_src_vpu_ff3_recovery(config):
    """Once an adversarial burst has left the delay lines, the ds and us outputs on target equal
    the reference for the sine alone."""
    proto = config_proto(config)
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
        c16k, c48k = check_ref(sig48k, proto, RECOVERY_TOL, sig16k)

    start = n_burst + len(proto) // 3 + 1
    ref_model.assert_close(c16k[start:], ref_ds(sine48k, proto)[start:], RECOVERY_TOL[0],
                           "16 kHz after the burst")
    ref_model.assert_close(c48k[3 * start:], ref_us(sine16k, proto)[3 * start:], RECOVERY_TOL[1],
                           "48 kHz after the burst")
