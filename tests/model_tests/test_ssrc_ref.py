# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""Tests for the SSRC reference (utils.ssrc_ref)."""
import pytest

from utils import ssrc_ref, stimulus


@pytest.mark.parametrize("fs_out", ssrc_ref.RATES)
@pytest.mark.parametrize("fs_in", ssrc_ref.RATES)
def test_rate_and_gain(fs_in, fs_out):
    """Each cascade changes the rate by fs_out / fs_in and has unity gain at 1 kHz."""
    n = 4096
    y = ssrc_ref.resample(stimulus.sine(1000, fs_in, n, -6.0), fs_in, fs_out)
    assert abs(len(y) - n * fs_out / fs_in) < 1
    level = stimulus.sine_level_dbfs(y[len(y) // 2:], 1000, fs_out)
    assert abs(level + 6.0) < 0.05
