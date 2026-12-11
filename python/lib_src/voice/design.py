# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Filter design, polyphase decomposition and quantisation for the voice SRCs.

Each prototype filter is designed at the higher (interpolated) sample rate. The
ff3 and rat prototypes have unity DC gain; the ff3v Remez prototype has -0.69 dB at
DC and +0.64 dB peak passband gain. The polyphase layouts returned here match the
order in which the C implementations index their coefficient arrays.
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
    """Quantise to int32 with ``q`` fractional bits, rounding toward zero."""
    return (np.asarray(x) * 2.0 ** q).astype(np.int32)


def ff3_coefs_q30(taps, num_phases=FF3_NUM_PHASES):
    """Q30 polyphase coefficients for the VPU ff3 SRC, ``[num_phases][taps_per_phase]``."""
    return to_fixed(polyphase(taps, num_phases, reverse=True), 30)


def rat_coefs_q30(taps, num_phases):
    """Q30 polyphase coefficients for the VPU rational factor SRC."""
    return to_fixed(polyphase(taps, num_phases), 30)


def headroom_gain(taps):
    """Gain of the headroom set for an absolute-level prototype (``headroom.headroom_gain``
    of its peak gain)."""
    return headroom.headroom_gain(headroom.peak_gain(taps))


def legacy_ff3v_coefs(taps, num_phases=LEGACY_FF3V_NUM_PHASES, gain=1.0):
    """
    Downsampler and upsampler coefficients for the src_ds3_voice/src_us3_voice functions.

    The downsampler table is the taps scaled by ``gain`` (e.g. ``headroom_gain(taps)`` for
    the headroom set); the upsampler table also carries the upsampling gain of num_phases.
    Both are rounded to Q30 and every output is the accumulator plus 2^29, saturated and
    extracted at bit 30.

    Returns a dict with ``ds_flat`` and ``us_flat`` (natural order Q30) and ``ds`` and
    ``us`` (``[num_phases][taps_per_phase]`` Q30, reversed phase order).
    """
    scaled = np.asarray(taps) * gain
    out = {}
    for name, t in (("ds", scaled), ("us", scaled * num_phases)):
        flat = headroom.quantise(t, 30)
        l1 = headroom.branch_l1(flat, [np.arange(len(flat))] if name == "ds"
                                else [np.arange(p, len(flat), num_phases) for p in range(num_phases)])
        assert headroom.scalar_wrap_free(l1, 30), f"Q30 {name} taps could wrap the 64-bit accumulator"
        out[name + "_flat"] = flat
        out[name] = headroom.quantise(polyphase(t, num_phases, reverse=True), 30)
    return out


def ff3v_tables(absolute=False):
    """
    ``legacy_ff3v_coefs`` of the library design for the headroom or absolute-level set.

    For the headroom set it asserts that a full-scale fs/4 sine does not saturate either
    quantised table (``headroom.worst_case_sine_peak`` of the Q30 integers at Q31 scale).
    """
    taps = ff3_legacy_remez()
    out = legacy_ff3v_coefs(taps, gain=1.0 if absolute else headroom_gain(taps))
    if not absolute:
        for name, factor in (("ds", 1), ("us", LEGACY_FF3V_NUM_PHASES)):
            peak = headroom.worst_case_sine_peak(out[name + "_flat"] * 2, factor)
            assert peak < 1.0, f"headroom {name} table: fs/4 peak {peak:.4f} saturates"
    return out
