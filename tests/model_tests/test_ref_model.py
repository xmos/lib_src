# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""Tests for the reference model (utils.ref_model)."""
import numpy as np
import pytest

from lib_src.headroom import INT32_MAX, INT32_MIN
from utils import ref_model


def direct(x, h, up, down, phase):
    """Zero-stuff, convolve and decimate, written out."""
    stuffed = np.zeros(len(x) * up)
    stuffed[::up] = x
    return np.convolve(stuffed, h)[:len(stuffed)][phase::down]


@pytest.mark.parametrize("up,down,phase", [(1, 1, 0), (3, 1, 0), (1, 3, 2), (2, 3, 2), (3, 2, 0),
                                           (160, 147, 5)])
def test_resample_matches_direct(up, down, phase):
    rng = np.random.default_rng(0)
    x = rng.uniform(-2**30, 2**30, 300)
    h = rng.uniform(-0.1, 0.1, 48)
    y = ref_model.resample(x, h, up, down, phase)
    ref = direct(x, h, up, down, phase)
    assert len(y) == len(ref)
    np.testing.assert_allclose(y, ref, rtol=0, atol=1e-6)


def test_resample_clips():
    y = ref_model.resample(np.array([INT32_MAX, INT32_MIN]), np.array([2.0]))
    np.testing.assert_array_equal(y, [INT32_MAX, INT32_MIN])


def test_assert_close():
    ref = np.array([0.0, 10.0, -10.0])
    assert ref_model.assert_close(np.array([1, 10, -10]), ref, 1) == 1
    with pytest.raises(AssertionError):
        ref_model.assert_close(np.array([2, 10, -10]), ref, 1)
    for dut in ([0, 10], [0, 10, -10, 0], []):
        with pytest.raises(AssertionError, match="samples|no output"):
            ref_model.assert_close(np.array(dut), ref, 1)


def test_assert_noise():
    """-166 dBFS is an RMS error of 7.6 LSB."""
    ref = np.zeros(1000)
    sign = np.resize([1, -1], 1000)
    ref_model.assert_noise(7 * sign, ref, -166)
    ref_model.assert_noise(ref, ref, -166)
    with pytest.raises(AssertionError):
        ref_model.assert_noise(8 * sign, ref, -166)
    with pytest.raises(AssertionError):
        ref_model.assert_noise(7 * sign, ref, -170)
    with pytest.raises(AssertionError, match="samples"):
        ref_model.assert_noise(ref[:-1], ref, -166)
    with pytest.raises(AssertionError, match="the limit is above"):
        ref_model.assert_noise(ref, ref, -165)
