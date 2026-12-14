# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Fixed-point rules shared by every lib_src coefficient table.

- Quantisation rounds to nearest, ties to even (``np.round``), at scale 2**q.
- A full-scale fs/4 sine has a peak of sqrt(2); ``worst_case_sine_peak`` gives a filter's
  output peak for it.
- A coefficient table is wrap-free on a 64-bit scalar accumulator when, for every
  polyphase branch, sum(|int coefficient|) * 2**31 plus the rounding term stays below 2**63.

Tables are generated with ``python -m lib_src.coefs``.
"""
import numpy as np
from scipy import signal

INT32_MAX = 2**31 - 1
INT32_MIN = -(2**31)


def quantise(x, q):
    """Round ``x * 2**q`` to nearest (ties to even) and check it fits int32."""
    v = np.round(np.asarray(x, dtype=np.float64) * 2.0**q).astype(np.int64)
    assert v.min() >= INT32_MIN and v.max() <= INT32_MAX, "coefficient does not fit int32"
    return v


def peak_gain(taps, factor=1):
    """Peak magnitude response of ``taps`` (floats) divided by the interpolation ``factor``.

    The response is evaluated at 8192 frequencies from DC to Nyquist inclusive.
    """
    _, h = signal.freqz(np.asarray(taps, dtype=np.float64), worN=8192, include_nyquist=True)
    return np.abs(h).max() / factor


def worst_case_sine_peak(taps, factor):
    """Peak output for a full-scale sine with the largest possible intersample peak.

    ``taps`` are Q31 integers (or floats scaled by 2**31) in natural order. A sine sampled
    at fs/4 and +/-45 degrees ([1, 1, -1, -1]) has amplitude sqrt(2) for a sample peak of 1.
    Returns the larger of that sequence's exact steady-state peak and sqrt(2) times the
    filter's peak gain at any frequency.
    """
    h = np.asarray(taps, dtype=np.float64) / 2**31
    x = np.zeros(4 * factor * (len(h) // factor + 8))
    x[::factor] = np.resize([1.0, 1.0, -1.0, -1.0], len(x) // factor)
    y = np.convolve(x, h)[len(h):len(x)]
    return max(np.sqrt(2) * peak_gain(h, factor), np.abs(y).max())


def branch_l1(int_taps, branches):
    """Largest sum(|coefficient|) over ``branches`` (a list of index arrays) of ``int_taps``."""
    a = np.abs(np.asarray(int_taps, dtype=np.int64))
    return max(int(a[b].sum()) for b in branches)


def scalar_wrap_free(l1_int, q):
    """True if a branch with integer L1 ``l1_int`` cannot wrap the 64-bit maccs accumulator.

    The worst case is every input at -2**31 against the coefficient signs, plus the
    2**(q-1) rounding term.
    """
    return l1_int * 2**31 + 2 ** (q - 1) < 2**63
