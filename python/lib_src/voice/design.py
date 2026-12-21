# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Filter design, polyphase decomposition and quantisation for the voice SRCs.

Each prototype filter is designed at the higher (interpolated) sample rate and
has unity DC gain. The polyphase layouts returned here match the order in which
the C implementations index their coefficient arrays.
"""
import numpy as np
from scipy import optimize, signal

from .. import headroom

# Factor of 3, 48 <-> 16 kHz
FS_3 = 48000
FACTOR_3 = 3
# The stopband starts at the image of the passband edge, so that aliases only land above 7 kHz
F_PASS_3 = 7000
F_STOP_3 = 9000

# Rational factor 2/3 and 3/2, 48 <-> 32 kHz, designed at 96 kHz
FS_2_3 = 96000
F_PASS_2_3 = 14000
F_STOP_2_3 = 18000

# The 48 tap 2/3 and 3/2 SRCs, at 96 kHz. 48 taps cannot reach the 14 and 18 kHz edges of the
# 96 tap design, so the stopband starts at the image of a 12 kHz passband edge.
F_PASS_2_3_48T = 12000
F_STOP_2_3_48T = 20000

# The XS3 VPU kernels accumulate tap t of a branch in lane t % VPU_LANES
VPU_LANES = 8

# Designs aim this far inside their limits, to stay within them after quantisation
DESIGN_MARGIN = 0.995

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


def band_limits(taps, fs, f_pass, f_stop):
    """Largest passband error and stopband level of ``taps`` in dB, as a (ripple, stop) pair."""
    passband = signal.freqz(taps, worN=np.linspace(0, f_pass, 8192), fs=fs)[1]
    stopband = signal.freqz(taps, worN=np.linspace(f_stop, fs / 2, 8192), fs=fs)[1]
    ripple_db = np.abs(20 * np.log10(np.abs(passband))).max()
    return ripple_db, 20 * np.log10(np.abs(stopband).max())


def lowpass(num_taps, fs, f_pass, f_stop, ripple_db, stop_db, points):
    """
    Linear phase low-pass with a weighted least squares response within peak limits.

    It minimises the stopband energy plus 1e-3 times the mean square passband error.
    ``num_taps`` is even. The passband stays within +-``ripple_db``, which is a number or a
    function of frequency, and the stopband below ``stop_db``. ``points`` is a list of
    (frequency Hz, min dB or None, max dB or None).
    """
    def basis(freqs):
        # Maps the second half of the taps to the zero phase response
        delays = np.arange(num_taps // 2) + 0.5
        return 2 * np.cos(2 * np.pi * np.outer(freqs, delays) / fs)

    def from_db(x):
        return 10 ** (np.asarray(x) / 20)

    pass_freqs = np.linspace(0, f_pass, 6 * num_taps)
    stop_freqs = np.linspace(f_stop, fs / 2, 10 * num_taps)
    passband, stopband = basis(pass_freqs), basis(stop_freqs)
    ripple = ripple_db(pass_freqs) if callable(ripple_db) else np.full(len(pass_freqs), ripple_db)
    min_gain, max_gain = from_db(-ripple * DESIGN_MARGIN), from_db(ripple * DESIGN_MARGIN)
    max_stop = np.full(len(stop_freqs), from_db(stop_db) * DESIGN_MARGIN)

    # Minimise |a @ x - b|. The passband weight conditions the problem and lowers the average
    # ripple, for about 1 dB more stopband energy.
    weight = np.sqrt(1e-3 / len(pass_freqs))
    a = np.vstack([weight * passband, stopband / np.sqrt(len(stop_freqs))])
    b = np.concatenate([np.full(len(pass_freqs), weight), np.zeros(len(stop_freqs))])

    # Subject to g @ x >= h
    g = [passband, -passband, stopband, -stopband]
    h = [min_gain, -max_gain, -max_stop, -max_stop]
    for freq, min_db, max_db in points:
        if min_db is not None:
            g.append(basis([freq]))
            h.append([from_db(min_db)])
        if max_db is not None:
            # The response can be negative, so bound both signs
            g += [-basis([freq]), basis([freq])]
            h += [[-from_db(max_db)], [-from_db(max_db)]]
    g, h = np.vstack(g), np.concatenate(h)

    # Least distance programming with nnls: Lawson and Hanson, Solving Least Squares Problems, ch. 23
    q, r = np.linalg.qr(a)
    centre = q.T @ b
    g = np.linalg.solve(r.T, g.T).T
    h = h - g @ centre
    scale = np.linalg.norm(np.column_stack([g, h]), axis=1)
    lhs = np.vstack([g.T, h]) / scale
    rhs = np.zeros(len(lhs))
    rhs[-1] = 1
    u, _ = optimize.nnls(lhs, rhs, maxiter=50 * len(h))
    residual = lhs @ u - rhs
    half = np.linalg.solve(r, centre - residual[:-1] / residual[-1])
    taps = np.concatenate([half[::-1], half])

    # nnls gives no useful solution when the limits cannot all be met
    gain = passband @ half
    assert np.all((gain >= from_db(-ripple)) & (gain <= from_db(ripple))), "ripple limit not met"
    assert np.all(np.abs(stopband @ half) <= max_stop / DESIGN_MARGIN), "stopband limit not met"
    return taps


def ripple_3_72t(freqs):
    """Passband limit in dB of the 72 tap design, which relaxes above 6.3 kHz."""
    return np.interp(freqs, [6330, F_PASS_3], [0.048, 0.19])


def lowpass_3(num_taps):
    """8 kHz low-pass prototype for the 48 <-> 16 kHz SRCs, with 72 or 96 taps."""
    if num_taps == 96:
        return lowpass(96, FS_3, F_PASS_3, F_STOP_3, ripple_db=0.02, stop_db=-85,
                       points=[(7500, -1.95, None)])
    if num_taps == 72:
        # check_response checks the 8 kHz bound at 8016 Hz
        return lowpass(72, FS_3, F_PASS_3, F_STOP_3, ripple_db=ripple_3_72t, stop_db=-69,
                       points=[(7500, -2.95, None), (8016, None, -10.05)])
    raise ValueError(f"no factor of 3 design with {num_taps} taps")


def lowpass_2_3():
    """
    16 kHz low-pass prototype for the 48 <-> 32 kHz SRCs, with 96 taps.

    Its band edges are the same fractions of its sample rate as those of the 96 tap factor of 3
    design, so the taps are the same.
    """
    return lowpass_3(96)


def lowpass_2_3_48t():
    """16 kHz low-pass prototype for the 48 <-> 32 kHz SRCs, with 48 taps."""
    return lowpass(48, FS_2_3, F_PASS_2_3_48T, F_STOP_2_3_48T, ripple_db=0.02, stop_db=-80,
                   points=[])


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
    """Q30 table for a 48 -> 32 kHz downsampler, with its x2 interpolation gain folded in."""
    return polyphase_q30(np.asarray(taps) * 2, 2)


def coeffs_3_2_q30(taps):
    """Q30 table for a 32 -> 48 kHz upsampler, with its x3 upsampling gain folded in."""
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


def tables_3(num_taps):
    """
    Q30 ds and us tables of the factor of 3 design with 72 or 96 taps.

    The scalar src_ds_3_72t and src_us_3_72t output (sum + 2^29) >> 30, saturated, where sum
    is the 64-bit accumulator of Q30 products. Asserts that it cannot wrap.
    """
    taps = lowpass_3(num_taps)
    ds, us = coeffs_ds_3_q30(taps), coeffs_us_3_q30(taps)
    # The downsampler sums every tap into one output, the upsampler one phase
    for name, branches in (("ds", ds.reshape(1, -1)), ("us", us)):
        l1 = int(np.abs(branches.astype(np.int64)).sum(axis=1).max())
        assert headroom.scalar_wrap_free(l1, 30), f"the 64-bit {name} accumulator could wrap"
    return ds, us


def tables_2_3():
    """Q30 ds and us tables of the rational factor design."""
    taps = lowpass_2_3()
    return coeffs_2_3_q30(taps), coeffs_3_2_q30(taps)


def tables_2_3_48t():
    """Q30 ds and us tables of the 48 tap rational factor design."""
    taps = lowpass_2_3_48t()
    return coeffs_2_3_q30(taps), coeffs_3_2_q30(taps)
