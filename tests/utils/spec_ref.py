# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Reference outputs for the lib_src filter scaling and saturation contract.

The reference computes each FIR exactly from the integer coefficients actually used,
adds half an LSB, floors, and clamps to the engine's range: ASYMM_CLAMP [INT32_MIN, INT32_MAX]
where outputs saturate on the CPU (lsats + lextract, or C as in the VPU voice SRCs),
SYMM_CLAMP [-INT32_MAX, INT32_MAX] where they saturate on the XS3 VPU (vlsat).
Multistage paths call it once per stage, so every stage saturates (requirement 6).
With ``clamp=None`` the reference is the unrounded accumulator in float64, for measuring
arithmetic noise.
"""
import numpy as np

from lib_src.headroom import INT32_MAX, INT32_MIN

ASYMM_CLAMP = (INT32_MIN, INT32_MAX)
SYMM_CLAMP = (-INT32_MAX, INT32_MAX)


def exact_convolve(x, h):
    """Full convolution of int32 ``x`` with int32 ``h`` as exact Python ints (object array)."""
    x = np.asarray(x, dtype=np.int64)
    h = np.asarray(h, dtype=np.int64)
    # A full-scale sum can exceed int64 and float64 loses bits. Convolving 16-bit halves keeps each
    # int64 partial sum exact and is ~30x faster than convolving Python ints (dtype=object)
    hi, lo = x >> 16, x & 0xFFFF
    a = np.convolve(hi, h).astype(object)
    b = np.convolve(lo, h).astype(object)
    return a * 65536 + b


def round_clamp(acc, q, clamp=ASYMM_CLAMP):
    """Round the exact accumulator ``acc`` (scale 2**q) to nearest, ties up, then clamp.

    With ``clamp=None``, return the unrounded ``acc / 2**q`` as float64 instead.
    """
    if clamp is None:
        return np.array([int(v) / 2**q for v in acc], dtype=np.float64)
    half = 1 << (q - 1)
    y = np.array([(int(v) + half) >> q for v in acc], dtype=object)
    return np.clip(y, clamp[0], clamp[1]).astype(np.int64)


def interpolate(x, h, factor, q, clamp=ASYMM_CLAMP):
    """Upsample int ``x`` by ``factor`` with prototype ``h`` (Q``q``, xN gain included)."""
    stuffed = np.zeros(len(x) * factor, dtype=np.int64)
    stuffed[::factor] = x
    return round_clamp(exact_convolve(stuffed, h)[:len(stuffed)], q, clamp)


def decimate(x, h, factor, q, phase=0, clamp=ASYMM_CLAMP):
    """Downsample int ``x`` by ``factor``; output k is the full-rate sum at k*factor + phase."""
    acc = exact_convolve(x, h)[phase:len(x):factor]
    return round_clamp(acc, q, clamp)


def resample(x, h, up, down, q, phase=0, clamp=ASYMM_CLAMP):
    """Rational resampler: upsample by ``up``, filter with ``h`` (xup gain included), then
    output k is the sum at up-rate index k*down + phase."""
    stuffed = np.zeros(len(x) * up, dtype=np.int64)
    stuffed[::up] = x
    acc = exact_convolve(stuffed, h)[phase:len(stuffed):down]
    return round_clamp(acc, q, clamp)


def fir(x, h, q, clamp=ASYMM_CLAMP):
    """Single-rate FIR."""
    return round_clamp(exact_convolve(x, h)[:len(x)], q, clamp)


def ds3_voice(x, coefs, clamp=ASYMM_CLAMP):
    """src_ds3_voice with ``design.ff3v_tables`` tables, bit for bit (unrounded with clamp=None)."""
    return decimate(x, coefs["ds_flat"], 3, 30, phase=2, clamp=clamp)


def us3_voice(x, coefs, clamp=ASYMM_CLAMP):
    """src_us3_voice with ``design.ff3v_tables`` tables, bit for bit (unrounded with clamp=None)."""
    return interpolate(x, coefs["us_flat"], 3, 30, clamp=clamp)


def trim(out, ref):
    """Both signals cut to the shorter length."""
    n = min(len(out), len(ref))
    return np.asarray(out)[:n], np.asarray(ref)[:n]


def max_abs_error(out, ref):
    return int(np.max(np.abs(np.asarray(out, dtype=np.int64) - np.asarray(ref, dtype=np.int64))))


def sign_flips(out, ref):
    """Number of samples whose sign is opposite to the reference (a wrapped accumulator)."""
    out = np.asarray(out, dtype=np.int64)
    ref = np.asarray(ref, dtype=np.int64)
    return int(np.sum((np.sign(out) * np.sign(ref)) < 0))
