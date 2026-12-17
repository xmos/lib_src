# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Reference model for the synchronous SRCs: a float64 FIR resampler with the SRC's own taps.

Each test compares an SRC's output with ``resample`` using ``assert_close``, within a
tolerance in LSB that covers the rounding of that implementation. The sine tests also check
the power of the difference with ``assert_noise``, against a limit for that implementation.
A multistage SRC calls ``resample`` once per stage.
"""
import numpy as np
from scipy import signal

from lib_src.headroom import INT32_MAX, INT32_MIN

# The highest limit any SRC may use: 20 dB below the quantisation floor of a 24-bit output
MAX_NOISE_LIMIT_DBFS = -166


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


def assert_length(dut, ref, msg=""):
    """``dut`` is not empty and has as many samples as ``ref``; returns that number."""
    assert len(dut) > 0, f"{msg}: no output to compare"
    assert len(dut) == len(ref), f"{msg}: {len(dut)} samples, the reference has {len(ref)}"
    return len(dut)


def assert_close(dut, ref, atol, msg=""):
    """``dut`` has the length of ``ref`` and equals it within ``atol`` LSB; returns the error."""
    assert_length(dut, ref, msg)
    dut = np.asarray(dut, dtype=np.float64)
    err = np.max(np.abs(dut - ref))
    print(f"{msg}: max error {err:.3f} LSB, tolerance {atol} LSB")
    np.testing.assert_allclose(dut, ref, rtol=0, atol=atol, err_msg=msg)
    return err


def assert_noise(dut, ref, limit_dbfs, msg=""):
    """The arithmetic noise, ``dut`` - ``ref``, has a power below ``limit_dbfs`` relative to a
    full-scale sine. ``ref`` uses the SRC's quantised taps, so this excludes the filter design."""
    assert limit_dbfs <= MAX_NOISE_LIMIT_DBFS, f"{msg}: the limit is above {MAX_NOISE_LIMIT_DBFS} dBFS"
    assert_length(dut, ref, msg)
    power = np.mean((np.asarray(dut, dtype=np.float64) - ref) ** 2)
    # The floor on the power keeps the logarithm finite for an exact output
    noise_dbfs = 10 * np.log10(max(power, 1e-9) / (INT32_MAX**2 / 2))
    print(f"{msg}: arithmetic noise {noise_dbfs:.2f} dBFS, limit {limit_dbfs} dBFS")
    assert noise_dbfs < limit_dbfs, f"{msg}: arithmetic noise {noise_dbfs:.2f} dBFS is above {limit_dbfs} dBFS"
