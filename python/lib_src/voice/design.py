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
from ..headroom import HEADROOM_DB, HEADROOM_GAIN  # noqa: F401 (re-exported)

FF3_FS = 48000
FF3_NUM_PHASES = 3
FF3_TAPS_PER_PHASE = 32

RAT_FS = 96000
RAT_NUM_TAPS = 96
RAT_NUM_PHASES_DS = 2
RAT_NUM_PHASES_US = 3

LEGACY_FF3V_NUM_PHASES = 3
LEGACY_FF3V_TAPS_PER_PHASE = 24

# The XS3 VPU kernels accumulate tap t of a branch in lane t % VPU_LANES
VPU_LANES = 8

# (frequency Hz, min dB or None, max dB) points the designed responses must meet
FF3_RESPONSE_BOUNDS = [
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
FF3_72_RESPONSE_BOUNDS = [
    (10500, None, -6),
    (8000, None, -10),
    (7500, -3, 0.05),
    (6300, -0.05, 0.05),
    (5000, -0.05, 0.05),
    (200, -0.05, 0.05),
    (180, -0.05, 0.05),
    (100, -0.05, 0.05),
]

RAT_RESPONSE_BOUNDS = [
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
FF3_KAISER_PARAMS = {
    96: (7600, 8400, 4.0),
    72: (7150, 8400, 1.2),
}


def ff3_response_bounds(num_taps):
    """Response bounds the ``num_taps`` long ff3 Kaiser design must meet."""
    return FF3_72_RESPONSE_BOUNDS if num_taps == 72 else FF3_RESPONSE_BOUNDS


def ff3_kaiser(num_taps=FF3_NUM_PHASES * FF3_TAPS_PER_PHASE, check=True):
    """
    8 kHz low-pass prototype for the 48 <-> 16 kHz VPU SRC (Kaiser window).

    Lengths without an entry in ``FF3_KAISER_PARAMS`` use the 96 tap parameters.
    """
    f_lo, f_hi, beta = FF3_KAISER_PARAMS.get(num_taps, FF3_KAISER_PARAMS[96])
    taps = signal.firwin2(num_taps, [0, f_lo, f_hi, 0.5 * FF3_FS], [1, 1, 0, 0],
                          window=("kaiser", beta), fs=FF3_FS)
    if check:
        check_response(taps, FF3_FS, ff3_response_bounds(num_taps))
    return taps


def ff3_legacy_remez(num_taps=LEGACY_FF3V_NUM_PHASES * LEGACY_FF3V_TAPS_PER_PHASE):
    """
    8 kHz low-pass prototype used by the deprecated src_ds3_voice/src_us3_voice
    functions (Remez, 72 taps). Kept to compare against the newer designs.
    """
    return signal.remez(num_taps, [0, 7300, 8700, 0.5 * FF3_FS], [1, 0], weight=[.008, 1],
                        fs=FF3_FS)


def rat_kaiser(num_taps=RAT_NUM_TAPS, check=True):
    """16 kHz low-pass prototype for the 48 <-> 32 kHz VPU SRC (Kaiser, beta 3.2)."""
    taps = signal.firwin2(num_taps, [0, 15000, 17000, 0.5 * RAT_FS], [1, 1, 0, 0],
                          window=("kaiser", 3.2), fs=RAT_FS)
    if check:
        check_response(taps, RAT_FS, RAT_RESPONSE_BOUNDS)
    return taps


def polyphase(taps, num_phases, reverse=False):
    """
    Split ``taps`` into ``num_phases`` sub-filters, ``phases[p][t] = taps[t * num_phases + p]``.

    With ``reverse=True`` the phase order is reversed, i.e.
    ``phases[p][t] = taps[t * num_phases + (num_phases - 1 - p)]``. This is the
    layout used by the fixed factor of 3 implementations.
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


def ff3_coefs_q30(taps, num_phases=FF3_NUM_PHASES):
    """Q30 polyphase coefficients for the VPU ff3 SRC, ``[num_phases][taps_per_phase]``."""
    return to_fixed(polyphase(taps, num_phases, reverse=True), 30)


def rat_coefs_q30(taps, num_phases):
    """
    Q30 polyphase coefficients for the VPU rational factor SRC, without the rate gain.

    src_rat_2_3_96t_ds and src_rat_3_2_96t_us take tables with the gain folded in: use
    ``rat_ds_coefs_q30`` and ``rat_us_coefs_q30``.
    """
    return to_fixed(polyphase(taps, num_phases), 30)


def rat_ds_coefs_q30(taps):
    """Q30 table for the 48 -> 32 kHz SRC, with its x2 interpolation gain folded in."""
    return rat_coefs_q30(np.asarray(taps) * RAT_NUM_PHASES_DS, RAT_NUM_PHASES_DS)


def rat_us_coefs_q30(taps):
    """Q30 table for the 32 -> 48 kHz SRC, with its x3 upsampling gain folded in."""
    return rat_coefs_q30(np.asarray(taps) * RAT_NUM_PHASES_US, RAT_NUM_PHASES_US)


def check_vpu_table(table, factor, l1_limit, headroom_set, reverse=False, gain=1):
    """
    Assert the static Q rules for a VPU Q30 polyphase table; return (branch L1, fs/4 peak).

    The largest branch L1, in units of 2**30, must be below ``l1_limit``, and the L1 of every
    VPU lane (taps i, i+8, ... of a branch) must be below 1, so that each lane fits in the 32 bits
    the kernels sum it from. For a headroom table, the fs/4 peak of the table's own integers, upsampled
    by ``factor`` with ``gain`` applied, must stay below full scale; the peak is None for an
    absolute-level table.
    """
    table = np.asarray(table, dtype=np.int64)
    l1 = np.abs(table).sum(axis=1).max() / 2**30
    assert l1 < l1_limit, f"branch L1 {l1:.3f} is not below {l1_limit}"
    lane_l1 = np.abs(table).reshape(len(table), -1, VPU_LANES).sum(axis=1).max() / 2**30
    assert lane_l1 < 1, f"lane L1 {lane_l1:.3f} is not below 1"
    peak = None
    if headroom_set:
        peak = headroom.worst_case_sine_peak(2 * gain * prototype(table, reverse), factor)
        assert peak < 1.0, f"fs/4 peak {peak:.4f} saturates"
    return l1, peak


def check_ff3_table(table, headroom_set):
    """
    Static Q check of a VPU ff3 table (``check_vpu_table``).

    The downsampler and upsampler share the table and the upsampler applies the x3 in C,
    so each branch needs L1 < 1.
    """
    return check_vpu_table(table, len(table), 1, headroom_set, reverse=True, gain=len(table))


def check_rat_table(table, headroom_set):
    """
    Static Q check of a VPU rat ds or us table (``check_vpu_table``).

    The table carries its rate gain; the lane rule of ``check_vpu_table`` bounds each branch
    to L1 < 8.
    """
    return check_vpu_table(table, len(table), VPU_LANES, headroom_set)


def headroom_gain(taps):
    """Gain of the headroom set for a prototype with unity DC gain (``headroom.headroom_gain``)."""
    return headroom.headroom_gain(headroom.peak_gain(taps))


def ff3_table(absolute=False, num_taps=FF3_NUM_PHASES * FF3_TAPS_PER_PHASE):
    """Q30 table of the library ff3 design for the headroom or absolute-level set."""
    taps = ff3_kaiser(num_taps)
    return ff3_coefs_q30(taps * (1.0 if absolute else headroom_gain(taps)))


def rat_tables(absolute=False):
    """Q30 ds and us tables of the library rat design for the headroom or absolute-level set."""
    taps = rat_kaiser()
    scaled = taps * (1.0 if absolute else headroom_gain(taps))
    return rat_ds_coefs_q30(scaled), rat_us_coefs_q30(scaled)


def legacy_ff3v_coefs(taps, num_phases=LEGACY_FF3V_NUM_PHASES):
    """
    Coefficients and output compensation for the deprecated ff3v functions.

    The taps are normalised by sum(|taps|) so the accumulator can never exceed
    full scale. The output is then scaled back up by ``comp_*`` and shifted
    right by ``comp_q_*`` with saturation.

    Returns a dict with ``coefs`` (``[num_phases][taps_per_phase]`` Q31,
    reversed phase order) and the
    ``comp_ds``, ``comp_q_ds``, ``comp_us`` and ``comp_q_us`` constants.
    """
    pass_band_atten = np.sum(np.abs(taps))
    upsampling_atten = num_phases
    scaled = np.asarray(taps) / pass_band_atten

    q_ds = 30 - int(np.log2(pass_band_atten) + 0.5)
    q_us = 30 - int(np.log2(pass_band_atten * upsampling_atten) + 0.5)

    def q31(x):
        return np.array([int(c * (2**31 - 1)) for c in np.ravel(x)], np.int64).reshape(np.shape(x))

    return {
        "coefs": q31(polyphase(scaled, num_phases, reverse=True)),
        "comp_q_ds": q_ds,
        "comp_ds": int(((2**q_ds) - 1) * pass_band_atten),
        "comp_q_us": q_us,
        "comp_us": int(((2**q_us) - 1) * pass_band_atten * upsampling_atten),
    }
