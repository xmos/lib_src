# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Test signals of the lib_src filter scaling and saturation spec. All are int64 arrays of
Q31 samples at the filter's input rate; ``fit`` converts one to the int32 test app input.
``sine_level_dbfs`` measures a sine at the output.
"""
import numpy as np

from lib_src.headroom import INT32_MAX


def adversarial(branch_taps, pad=None):
    """Input that drives one polyphase branch to its largest positive sum, INT32_MAX * L1.

    ``branch_taps`` are the branch's coefficients in delay order (tap k multiplies the
    input k samples back). For an interpolator pass one branch, whose taps are one
    low-rate input sample apart; for a decimator pass the whole prototype. Negate it for
    the largest negative sum. Zeros of length ``pad`` (default the branch length)
    surround the burst.
    """
    c = np.asarray(branch_taps, dtype=np.int64)[::-1]
    burst = np.sign(c) * INT32_MAX
    pad = len(c) if pad is None else pad
    z = np.zeros(pad, dtype=np.int64)
    return np.concatenate([z, burst, z])


def aligned_bursts(branch_taps, factor):
    """The ``adversarial`` burst and its negation, starting at each of the ``factor`` input
    alignments. The length is a multiple of ``factor``, so sequences can be concatenated."""
    burst = adversarial(branch_taps)
    return np.concatenate([np.pad(sign * burst, (shift, -(shift + len(burst)) % factor))
                           for shift in range(factor) for sign in (1, -1)])


def fs4_upsampler(n):
    """Full-scale [1, 1, -1, -1]: a sine at fs/4 with peak sqrt(2) FS."""
    return np.resize(np.array([INT32_MAX, INT32_MAX, -INT32_MAX, -INT32_MAX], dtype=np.int64), n)


def fs4_downsampler(ratio, n):
    """Full-scale square wave at f_out/4, for f_in = ``ratio`` * f_out: 2*ratio samples high,
    2*ratio low at f_in."""
    half = round(2 * ratio)
    period = np.concatenate([np.full(half, INT32_MAX), np.full(half, -INT32_MAX)])
    return np.resize(period.astype(np.int64), n)


def dc(level, n):
    return np.full(n, level, dtype=np.int64)


DC_LEVELS = (1, -1, 2**30, -(2**30))


def spec_suite(bursts, fs4, n=600):
    """Each burst and its negation, then ``fs4``, then idle, each of DC_LEVELS and idle again,
    ``n`` samples per level."""
    parts = [s * np.asarray(b, dtype=np.int64) for b in bursts for s in (1, -1)]
    parts += [fs4] + [dc(level, n) for level in (0, *DC_LEVELS, 0)]
    return np.concatenate(parts)


def sine(freq, fs, n, dbfs=-6.0):
    t = np.arange(n) / fs
    return np.round(10 ** (dbfs / 20) * INT32_MAX * np.sin(2 * np.pi * freq * t)).astype(np.int64)


def sine_level_dbfs(y, freq, fs):
    """Level of the ``freq`` component of ``y`` (sampled at ``fs``), from a least-squares fit."""
    w = 2 * np.pi * freq / fs * np.arange(len(y))
    basis = np.column_stack([np.sin(w), np.cos(w), np.ones_like(w)])
    coef = np.linalg.lstsq(basis, np.asarray(y, dtype=np.float64), rcond=None)[0]
    return 20 * np.log10(np.hypot(coef[0], coef[1]) / INT32_MAX)


def recovery(burst, freq, fs, n):
    """The adversarial ``burst`` followed by a -6 dBFS sine of ``n`` samples."""
    return np.concatenate([np.asarray(burst, dtype=np.int64), sine(freq, fs, n)])


def fit(sig, n):
    """``sig`` cut or zero-padded to ``n`` samples, as int32."""
    out = np.zeros(n, dtype=np.int64)
    out[:min(n, len(sig))] = sig[:n]
    return out.astype(np.int32)
