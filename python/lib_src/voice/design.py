# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Filter design, polyphase decomposition and quantisation for the voice SRCs.

Each prototype filter is designed at the higher (interpolated) sample rate and
has unity DC gain. The polyphase layouts returned here match the order in which
the C implementations index their coefficient arrays.
"""
import numpy as np
from scipy import signal

from .. import headroom

# Factor of 3, 48 <-> 16 kHz
FS_3 = 48000
FACTOR_3 = 3
NUM_TAPS_3_KAISER = 96
NUM_TAPS_3_REMEZ = 72

# Rational factor 2/3 and 3/2, 48 <-> 32 kHz, designed at 96 kHz
FS_2_3 = 96000
NUM_TAPS_2_3_KAISER = 96

# The XS3 VPU kernels accumulate tap t of a branch in lane t % VPU_LANES
VPU_LANES = 8

# (frequency Hz, min dB or None, max dB) points the designed responses must meet
RESPONSE_BOUNDS_3 = [
    (10500, None, -6),
    (7500, -2, 0.05),
    (6300, -0.05, 0.05),
    (5000, -0.05, 0.05),
    (200, -0.05, 0.05),
    (180, -0.05, 0.05),
    (100, -0.05, 0.05),
]

# 72 taps cannot fall from -2 dB at 7.5 kHz to -10 dB at 8 kHz with a flat
# passband, so the 72 tap design trades 1 dB at 7.5 kHz for at least 10 dB of
# attenuation at 8 kHz (the 16 kHz Nyquist frequency).
RESPONSE_BOUNDS_3_72T = [
    (10500, None, -6),
    (8000, None, -10),
    (7500, -3, 0.05),
    (6300, -0.05, 0.05),
    (5000, -0.05, 0.05),
    (200, -0.05, 0.05),
    (180, -0.05, 0.05),
    (100, -0.05, 0.05),
]

RESPONSE_BOUNDS_2_3 = [
    (16000, None, -6),
    (15000, -2, 0.05),
    (14000, -0.05, 0.05),
    (12500, -0.05, 0.05),
    (5000, -0.05, 0.05),
    (200, -0.05, 0.05),
    (80, -0.05, 0.05),
]


def check_response(taps, fs, bounds):
    """
    Assert that the magnitude response of ``taps`` meets ``bounds``.

    Each bound is checked at the closest frequency bin of a 512 point
    ``scipy.signal.freqz``.
    """
    w, h = signal.freqz(taps)
    mag_db = 20 * np.log10(np.abs(h))
    freqs = 0.5 * fs * w / np.pi

    for freq, min_db, max_db in bounds:
        idx = np.abs(freqs - freq).argmin()
        assert mag_db[idx] < max_db, \
            f"{mag_db[idx]:.3f} dB at {freqs[idx]:.0f} Hz is above {max_db} dB"
        if min_db is not None:
            assert mag_db[idx] > min_db, \
                f"{mag_db[idx]:.3f} dB at {freqs[idx]:.0f} Hz is below {min_db} dB"


# firwin2 Kaiser parameters (transition start Hz, transition end Hz, beta) per
# number of taps. The 72 tap design starts its transition earlier and uses a low
# beta to reach -10 dB at 8 kHz, keeping ~-45 dB from 9 kHz (where the aliases
# and images that land inside the 0-7 kHz voice band start) and ~-62 dB from
# 12 kHz.
KAISER_PARAMS_3 = {
    96: (7600, 8400, 4.0),
    72: (7150, 8400, 1.2),
}


def response_bounds_3(num_taps):
    """Response bounds the ``num_taps`` long factor of 3 Kaiser design must meet."""
    return RESPONSE_BOUNDS_3_72T if num_taps == 72 else RESPONSE_BOUNDS_3


def kaiser_3(num_taps=NUM_TAPS_3_KAISER, check=True):
    """
    8 kHz low-pass prototype for the 48 <-> 16 kHz SRC (Kaiser window).

    Lengths without an entry in ``KAISER_PARAMS_3`` use the 96 tap parameters.
    """
    f_lo, f_hi, beta = KAISER_PARAMS_3.get(num_taps, KAISER_PARAMS_3[96])
    taps = signal.firwin2(num_taps, [0, f_lo, f_hi, 0.5 * FS_3], [1, 1, 0, 0],
                          window=("kaiser", beta), fs=FS_3)
    if check:
        check_response(taps, FS_3, response_bounds_3(num_taps))
    return taps


def remez_3(num_taps=NUM_TAPS_3_REMEZ):
    """8 kHz low-pass prototype for the 48 <-> 16 kHz src_ds_3_72t/src_us_3_72t SRC (Remez)."""
    return signal.remez(num_taps, [0, 7300, 8700, 0.5 * FS_3], [1, 0], weight=[.008, 1],
                        fs=FS_3)


def kaiser_2_3(num_taps=NUM_TAPS_2_3_KAISER, check=True):
    """16 kHz low-pass prototype for the 48 <-> 32 kHz SRC (Kaiser, beta 3.2)."""
    taps = signal.firwin2(num_taps, [0, 15000, 17000, 0.5 * FS_2_3], [1, 1, 0, 0],
                          window=("kaiser", 3.2), fs=FS_2_3)
    if check:
        check_response(taps, FS_2_3, RESPONSE_BOUNDS_2_3)
    return taps


def polyphase(taps, num_phases, reverse=False):
    """
    Split ``taps`` into ``num_phases`` sub-filters, ``phases[p][t] = taps[t * num_phases + p]``.

    With ``reverse=True`` the phase order is reversed, i.e.
    ``phases[p][t] = taps[t * num_phases + (num_phases - 1 - p)]``. This is the
    layout used by the factor of 3 implementations.
    """
    taps = np.asarray(taps)
    assert len(taps) % num_phases == 0, "number of taps must be a multiple of num_phases"
    phases = taps.reshape(-1, num_phases).T
    if reverse:
        phases = phases[::-1]
    return np.ascontiguousarray(phases)


def prototype(phases, reverse=False):
    """Natural-order taps of a ``polyphase`` table: the inverse of ``polyphase``."""
    phases = np.asarray(phases)
    if reverse:
        phases = phases[::-1]
    return phases.T.reshape(-1)


def to_fixed(x, q):
    """Quantise to int32 with ``q`` fractional bits, rounding to nearest (ties to even)."""
    return headroom.quantise(x, q).astype(np.int32)


def coeffs_ds_3_q30(taps):
    """Q30 table for a factor of 3 downsampler, ``[3][taps_per_phase]``."""
    return to_fixed(polyphase(taps, FACTOR_3, reverse=True), 30)


def coeffs_us_3_q30(taps):
    """Q30 table for a factor of 3 upsampler, with its x3 upsampling gain folded in."""
    return coeffs_ds_3_q30(np.asarray(taps) * FACTOR_3)


def polyphase_q30(taps, num_phases):
    """Q30 polyphase coefficients for the rational factor SRC, without the rate gain."""
    return to_fixed(polyphase(taps, num_phases), 30)


def coeffs_2_3_q30(taps):
    """Q30 table for src_ds_2_3_96t (48 -> 32 kHz), with its x2 interpolation gain folded in."""
    return polyphase_q30(np.asarray(taps) * 2, 2)


def coeffs_3_2_q30(taps):
    """Q30 table for src_us_3_2_96t (32 -> 48 kHz), with its x3 upsampling gain folded in."""
    return polyphase_q30(np.asarray(taps) * 3, 3)


def check_vpu_table(table):
    """
    Assert that no VPU lane can overflow with a Q30 polyphase table; return its largest lane L1.

    Lanes (taps i, i+8, ... of a branch) accumulate in 40 bits, but the kernels store lanes 0 - 6
    as 32 bits to add them up, so the sum of a lane's |coefficients| must be below 1.0. Lane 7 stays
    in 40 bits but is held to the same limit. The total is below 8.0 and 40 bits hold up to 256.0.
    """
    table = np.abs(np.asarray(table, dtype=np.int64))
    lane_l1 = table.reshape(len(table), -1, VPU_LANES).sum(axis=1).max() / 2**30
    assert lane_l1 < 1, f"lane L1 {lane_l1:.3f} is not below 1"
    return lane_l1


def tables_3_kaiser(num_taps=NUM_TAPS_3_KAISER):
    """Q30 ds and us tables of the factor of 3 Kaiser design."""
    taps = kaiser_3(num_taps)
    return coeffs_ds_3_q30(taps), coeffs_us_3_q30(taps)


def tables_2_3_kaiser():
    """Q30 ds and us tables of the library rational factor design."""
    taps = kaiser_2_3()
    return coeffs_2_3_q30(taps), coeffs_3_2_q30(taps)


def tables_3_72t_remez():
    """
    Q30 ds and us tables of the factor of 3 Remez design.

    The scalar src_ds_3_72t and src_us_3_72t output (sum + 2^29) >> 30, saturated, where sum
    is the 64-bit accumulator of Q30 products. Asserts that it cannot wrap.
    """
    taps = remez_3()
    ds, us = coeffs_ds_3_q30(taps), coeffs_us_3_q30(taps)
    # The downsampler sums every tap into one output, the upsampler one phase
    for name, branches in (("ds", ds.reshape(1, -1)), ("us", us)):
        l1 = int(np.abs(branches.astype(np.int64)).sum(axis=1).max())
        assert headroom.scalar_wrap_free(l1, 30), f"the 64-bit {name} accumulator could wrap"
    return ds, us
