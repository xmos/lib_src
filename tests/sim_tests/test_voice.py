# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests of the fixed ratio voice SRCs on xsim, by build config of fixed_ratio_voice_test:
  ff3_96t             src_ff3_96t_ds and src_ff3_96t_us (VPU)
  ff3_72t             src_ff3_72t_ds and src_ff3_72t_us, VPU implementation
  rat                 src_rat_2_3_96t_ds and src_rat_3_2_96t_us (VPU)
  ff3v_xs2, ff3v_xs3  src_ff3_72t_ds and src_ff3_72t_us, scalar implementation, with the
                      deprecated src_ff3v_fir_coefs filter

The app downsamples sig_48k.bin and upsamples to 48 kHz. The upsampler input is the low-rate
input file when there is one, otherwise the downsampler output. Both outputs must match the
reference resampler (utils.ref_model).

The limits in the test cases are pairs, for the (low rate, 48 kHz) outputs:
  atol   largest error against the reference, in LSB. The VPU rounds each product to Q31 before
         summing, so its limits are the errors measured on xsim, rounded up. ff3v rounds each
         output once, to nearest; its margin covers the float64 reference.
  thdn   THD+N in dB, ~3 dB above measured. Arithmetic precision limits the low-rate output of
         ff3 and ff3v, and image rejection the 48 kHz output.
  noise  power of the error against the reference, in dBFS: measured, rounded up to a whole dB.
"""
from dataclasses import dataclass
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal
import pytest

from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design
from utils import ref_model, stimulus
from utils.src_test_utils import assert_thdn

pytestmark = pytest.mark.main

APP = Path(__file__).parent / "fixed_ratio_voice_test"
FS_HIGH = 48000
# Each block is 3 samples at 48 kHz and ``Voice.low`` samples at the low rate
HIGH = 3
# Long enough for the AES17 THD+N method in audio_test_tools: more than one 8192 sample Welch
# segment at every rate, and plenty of signal left after the notch filter settling time.
SINE_LEN_S = 1.0
# Skip the filter start-up before measuring the output level
GAIN_SKIP_S = 0.1
# The output equals the reference within rounding, so the gain only differs from the filter
# response by rounding
GAIN_TOL_DB = 0.01
# Blocks of fs/4 input in the spec stimuli, and of sine after the recovery burst
FS4_BLOCKS = 600
RECOVERY_BLOCKS = 2048


@dataclass(frozen=True)
class Voice:
    """The filter in a build of the test app."""
    fs_low: int
    # Natural-order Q30 prototypes, with the upsampling gain included
    ds: np.ndarray
    us: np.ndarray
    # Amplitude of the sines relative to full scale
    level: float
    # Unquantised taps, to check the output level of a 48 kHz prototype against its response
    gain_taps: np.ndarray | None = None

    @property
    def low(self):
        """Low-rate samples per block."""
        return self.fs_low * HIGH // FS_HIGH

    def ref_ds(self, sig48k):
        """The outputs are computed when the last of a block's three input samples arrives."""
        return ref_model.resample(sig48k, self.ds / 2**30, self.low, HIGH, phase=HIGH - 1)

    def ref_us(self, sig_low):
        return ref_model.resample(sig_low, self.us / 2**30, HIGH, self.low)

    def ds_branches(self):
        return [self.ds[p::self.low] for p in range(self.low)]

    def us_branches(self):
        return [self.us[p::HIGH] for p in range(HIGH)]


FF3_96T = design.prototype(design.ff3_table(num_taps=96), reverse=True).astype(np.int64)
FF3_72T = design.prototype(design.ff3_table(num_taps=72), reverse=True).astype(np.int64)
RAT_DS, RAT_US = (design.prototype(table).astype(np.int64) for table in design.rat_tables())
FF3V = design.ff3v_tables()["flat"]
FF3V_TAPS = design.ff3_legacy_remez()

# The names are the build configs in fixed_ratio_voice_test/CMakeLists.txt
VOICES = {
    "ff3_96t": Voice(16000, FF3_96T, 3 * FF3_96T, level=0.8),
    "ff3_72t": Voice(16000, FF3_72T, 3 * FF3_72T, level=0.8),
    "rat": Voice(32000, RAT_DS, RAT_US, level=0.9),
    "ff3v_xs2": Voice(16000, FF3V, 3 * FF3V, level=0.8, gain_taps=FF3V_TAPS),
    "ff3v_xs3": Voice(16000, FF3V, 3 * FF3V, level=0.8, gain_taps=FF3V_TAPS),
}


def case(*args):
    """A test case whose ID leaves out the limits, for example ``rat-13997``."""
    return pytest.param(*args, id="-".join(str(arg) for arg in args if not isinstance(arg, tuple)))


def run(name, tmp_path, atol, sig48k, sig_low=None):
    """Run the test app and check its outputs against the reference within ``atol``; returns the
    (low rate, 48 kHz) outputs."""
    voice = VOICES[name]
    xe = APP / "bin" / name / f"{APP.name}_{name}.xe"
    low_khz = voice.fs_low // 1000
    sig48k.tofile(tmp_path / "sig_48k.bin")
    if sig_low is not None:
        sig_low.tofile(tmp_path / f"sig_{low_khz}k.bin")
    result = subprocess.run(["xsim", str(xe)], cwd=tmp_path, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    print(result.stdout)
    assert result.returncode == 0

    c_low = np.fromfile(tmp_path / f"sig_c_{low_khz}k.bin", dtype=np.int32)
    c48k = np.fromfile(tmp_path / "sig_c_48k.bin", dtype=np.int32)
    ref_model.assert_close(c_low, voice.ref_ds(sig48k), atol[0], "low-rate output")
    us_in = c_low if sig_low is None else sig_low
    ref_model.assert_close(c48k, voice.ref_us(us_in), atol[1], "48 kHz output")
    return c_low, c48k


def assert_gain(out, fs, sig48k, expected_db, msg):
    """The level of ``out`` relative to ``sig48k``, which verifies the gain held in the tables."""
    def rms(x, rate):
        return np.sqrt(np.mean(x[int(rate * GAIN_SKIP_S):].astype(np.float64) ** 2))

    gain_db = 20 * np.log10(rms(out, fs) / rms(sig48k, FS_HIGH))
    print(f"{msg}: gain {gain_db:.4f} dB, expected {expected_db:.4f} dB")
    assert abs(gain_db - expected_db) < GAIN_TOL_DB, \
        f"{msg}: gain {gain_db:.4f} dB is not within {GAIN_TOL_DB} dB of {expected_db:.4f} dB"


@pytest.mark.parametrize("name, freq, atol, thdn, noise", [
    case("ff3_96t", 997, (11.9, 21.1), (-160, -79), (-174, -169)),
    case("ff3_96t", 6997, (11.5, 18.7), (-160, -66), (-174, -169)),
    case("ff3_72t", 997, (9.6, 18.3), (-160, -61), (-175, -170)),
    case("ff3_72t", 6997, (10.9, 17.7), (-160, -43), (-175, -170)),
    case("rat", 997, (8.2, 6.3), (-131, -112), (-177, -179)),
    case("rat", 6997, (7.1, 6.4), (-141, -91), (-177, -179)),
    case("rat", 13997, (7.8, 6.7), (-125, -60), (-177, -179)),
    case("ff3v_xs2", 997, (0.501, 0.501), (-175, -59), (-194, -194)),
    case("ff3v_xs2", 6997, (0.501, 0.501), (-175, -61), (-194, -194)),
    case("ff3v_xs3", 997, (0.501, 0.501), (-175, -59), (-194, -194)),
    case("ff3v_xs3", 6997, (0.501, 0.501), (-175, -61), (-194, -194)),
])
def test_voice_sine(name, freq, atol, thdn, noise, tmp_path):
    """A sine down to the low rate and back to 48 kHz meets the THD+N, noise and gain limits."""
    voice = VOICES[name]
    sig48k = stimulus.sine(freq, FS_HIGH, round(SINE_LEN_S * FS_HIGH),
                           20 * np.log10(voice.level)).astype(np.int32)
    c_low, c48k = run(name, tmp_path, atol, sig48k)

    assert_thdn(c_low, voice.fs_low, freq, thdn[0], "low-rate output")
    assert_thdn(c48k, FS_HIGH, freq, thdn[1], "48 kHz output")
    ref_model.assert_noise(c_low, voice.ref_ds(sig48k), noise[0], "low-rate output")
    ref_model.assert_noise(c48k, voice.ref_us(c_low), noise[1], "48 kHz output")
    if voice.gain_taps is not None:
        # One pass through the filter for the low-rate output, two for the round trip
        response = signal.freqz(voice.gain_taps, worN=[freq], fs=FS_HIGH)[1][0]
        filter_db = 20 * np.log10(np.abs(response))
        assert_gain(c_low, voice.fs_low, sig48k, filter_db, "low-rate output")
        assert_gain(c48k, FS_HIGH, sig48k, 2 * filter_db, "48 kHz output")


@pytest.mark.parametrize("name, atol", [
    case("ff3_96t", (1.2, 1.3)),
    case("ff3_72t", (1.2, 1.3)),
    case("rat", (1.5, 1.2)),
    case("ff3v_xs2", (0.501, 0.501)),
    case("ff3v_xs3", (0.501, 0.501)),
])
def test_voice_spec_stimuli(name, atol, tmp_path):
    """fs/4, idle, DC and adversarial inputs match the reference, with ds and us each fed their own.

    ds and us get each branch's burst at every alignment, us also FS*[1, 1, -1, -1].
    The outputs reach both clamps.
    """
    voice = VOICES[name]
    low = voice.low
    sig48k = np.concatenate([stimulus.spec_suite([], stimulus.fs4_downsampler(HIGH / low, HIGH * FS4_BLOCKS))]
                            + [stimulus.aligned_bursts(b, HIGH) for b in voice.ds_branches()])
    sig_low = np.concatenate([stimulus.spec_suite([], stimulus.fs4_upsampler(low * FS4_BLOCKS))]
                             + [stimulus.aligned_bursts(b, low) for b in voice.us_branches()])
    blocks = max(-(-len(sig48k) // HIGH), -(-len(sig_low) // low))
    outputs = run(name, tmp_path, atol, stimulus.fit(sig48k, HIGH * blocks),
                  stimulus.fit(sig_low, low * blocks))

    for out in outputs:
        assert out.max() == INT32_MAX and out.min() == INT32_MIN


@pytest.mark.parametrize("name, atol", [
    case("ff3_96t", (5.2, 9.4)),
    case("ff3_72t", (3.6, 7.0)),
    case("rat", (3.8, 6.0)),
    case("ff3v_xs2", (0.501, 0.501)),
    case("ff3v_xs3", (0.501, 0.501)),
])
def test_voice_recovery(name, atol, tmp_path):
    """Once an adversarial burst has left the delay lines, the ds and us outputs on target equal
    the reference for the sine alone."""
    voice = VOICES[name]
    low = voice.low
    burst48k, burst_low = (stimulus.adversarial(max(branches, key=lambda b: np.abs(b).sum()), pad=0)
                           for branches in (voice.ds_branches(), voice.us_branches()))
    n_burst = max(-(-len(burst48k) // HIGH), -(-len(burst_low) // low))

    def inputs(scale):
        return [stimulus.recovery(scale * stimulus.fit(burst, per_block * n_burst).astype(np.int64),
                                  1000, fs, per_block * RECOVERY_BLOCKS).astype(np.int32)
                for burst, per_block, fs in ((burst48k, HIGH, FS_HIGH), (burst_low, low, voice.fs_low))]

    c_low, c48k = run(name, tmp_path, atol, *inputs(1))

    sine48k, sine_low = inputs(0)
    # The blocks after which the delay lines hold only the sine
    start = n_burst + len(voice.ds) // (HIGH * low) + 1
    ref_model.assert_close(c_low[low * start:], voice.ref_ds(sine48k)[low * start:], atol[0],
                           "low-rate output after the burst")
    ref_model.assert_close(c48k[HIGH * start:], voice.ref_us(sine_low)[HIGH * start:], atol[1],
                           "48 kHz output after the burst")
