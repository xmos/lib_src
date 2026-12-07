# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Host tests of the deprecated fixed factor of 3 voice SRC (src_ds3_voice / src_us3_voice)
using its bit-exact model, for both coefficient sets.
"""
import numpy as np
import pytest
from scipy import signal

from lib_src.voice import design, ff3v

FS_UP = 48000
FS_DOWN = 16000
INT32_MAX = np.iinfo(np.int32).max
INT32_MIN = np.iinfo(np.int32).min
TONE_HZ = 1000
TONE_AMPLITUDE = 0.5
LEVEL_TOL_DB = 0.05

TAPS = design.ff3_legacy_remez()
GAINS = {"headroom": design.headroom_gain(TAPS), "absolute": 1.0}


def coefs(coef_set):
    return design.legacy_ff3v_coefs(TAPS, gain=GAINS[coef_set])


def settled(x):
    return x[len(x) // 2:]


def num_saturated(x):
    return np.count_nonzero((x == INT32_MAX) | (x == INT32_MIN))


def fs4_upsampler_input(num_samples=4000):
    """Full-scale [1, 1, -1, -1] at 16 kHz: a 4 kHz sine with peak sqrt(2) FS."""
    return np.resize(np.array([INT32_MAX, INT32_MAX, INT32_MIN, INT32_MIN], np.int32), num_samples)


def fs4_downsampler_input(num_samples=12000):
    """Full-scale square wave at a quarter of the 16 kHz output rate (6 samples high, 6 low at 48 kHz)."""
    return np.resize(np.array([INT32_MAX] * 6 + [INT32_MIN] * 6, np.int32), num_samples)


def tone(fs, num_samples):
    n = np.arange(num_samples)
    return np.round(TONE_AMPLITUDE * INT32_MAX * np.sin(2 * np.pi * TONE_HZ * n / fs)).astype(np.int32)


def level_db(out, fs, ref_amplitude):
    """Level of the TONE_HZ component relative to ref_amplitude, from a fit over the settled half."""
    y = settled(out).astype(np.float64)
    w = 2 * np.pi * TONE_HZ / fs * np.arange(len(y))
    basis = np.stack([np.sin(w), np.cos(w), np.ones_like(w)], axis=1)
    c, *_ = np.linalg.lstsq(basis, y, rcond=None)
    return 20 * np.log10(np.hypot(c[0], c[1]) / ref_amplitude)


def test_headroom_fs4_does_not_saturate():
    c = coefs("headroom")
    assert num_saturated(settled(ff3v.us3(fs4_upsampler_input(), c))) == 0
    assert num_saturated(settled(ff3v.ds3(fs4_downsampler_input(), c))) == 0


def test_absolute_fs4_saturates():
    """The fs/4 input clips with the absolute-level set, so the headroom check can detect it."""
    assert num_saturated(settled(ff3v.us3(fs4_upsampler_input(), coefs("absolute")))) > 0


@pytest.mark.parametrize("coef_set", GAINS.keys())
def test_tone_level(coef_set):
    c = coefs(coef_set)
    filter_db = 20 * np.log10(np.abs(signal.freqz(TAPS, worN=[TONE_HZ], fs=FS_UP)[1][0]) * GAINS[coef_set])
    ref = TONE_AMPLITUDE * INT32_MAX

    out16k = ff3v.ds3(tone(FS_UP, 12000), c)
    assert abs(level_db(out16k, FS_DOWN, ref) - filter_db) < LEVEL_TOL_DB

    out48k = ff3v.us3(tone(FS_DOWN, 4000), c)
    assert abs(level_db(out48k, FS_UP, ref) - filter_db) < LEVEL_TOL_DB
