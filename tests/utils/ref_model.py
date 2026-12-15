# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Reference model for the synchronous SRCs: a float64 FIR resampler with the SRC's own taps.

Each test compares an SRC's output with ``resample`` using ``assert_close``, within a
tolerance in LSB that covers the rounding of that implementation. A multistage SRC
calls ``resample`` once per stage.
"""
import numpy as np
from scipy import signal

from lib_src.headroom import INT32_MAX, INT32_MIN


def resample(x, h, up=1, down=1, phase=0):
    """Zero-stuff ``x`` by ``up``, filter with ``h`` (the gain of ``up`` included), keep
    samples ``phase``, ``phase + down``, ... of the result and clip them to int32."""
    x = np.asarray(x, dtype=np.float64)
    # Leading zeros move up-rate sample k * down + phase to the decimator's sampling instants;
    # trailing zeros make the output long enough when h is shorter than up
    shift = (down - phase) % down
    h = np.concatenate([np.zeros(shift), h, np.zeros(up)])
    y = signal.upfirdn(h, x, up, down)[1 if shift else 0:]
    n = -(-(len(x) * up - phase) // down)
    return np.clip(y[:n], INT32_MIN, INT32_MAX)


def assert_close(dut, ref, atol, msg=""):
    """``dut`` equals ``ref`` within ``atol`` LSB over their common length; returns the error."""
    n = min(len(dut), len(ref))
    assert n > 0, f"{msg}: no output to compare"
    dut = np.asarray(dut[:n], dtype=np.float64)
    err = np.max(np.abs(dut - ref[:n]))
    print(f"{msg}: max error {err:.3f} LSB, tolerance {atol} LSB")
    np.testing.assert_allclose(dut, ref[:n], rtol=0, atol=atol, err_msg=msg)
    return err
