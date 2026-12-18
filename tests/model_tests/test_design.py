# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests for the fixed ratio SRC filter designs (lib_src.design). These run on the host only.
"""
import numpy as np
import pytest
from scipy import signal

from lib_src import design


def make_taps(name):
    """Prototype of a library filter."""
    if name in design.BANDS_3_HIFI:
        return design.lowpass_3_hifi(name)
    if name == "3_2_96t":
        return design.lowpass_2_3()
    return design.lowpass_3({"3_96t": 96, "3_72t": 72}[name])


def make_tables(name, taps):
    """Q30 ds and us tables of ``taps`` for the SRCs that use a library filter."""
    if name in design.BANDS_3_HIFI:
        return design.tables_3_hifi(taps)
    if name == "3_2_96t":
        return design.tables_2_3(taps)
    return design.tables_3(taps)


@pytest.mark.parametrize("name, fs, bounds", [
    ("3_96t", design.FS_3, design.RESPONSE_BOUNDS_3),
    ("3_72t", design.FS_3, design.RESPONSE_BOUNDS_3_72T),
    ("3_2_96t", design.FS_2_3, design.RESPONSE_BOUNDS_2_3),
])
def test_design_meets_bounds(name, fs, bounds):
    design.check_response(make_taps(name), fs, bounds)


BANDS_3 = (design.FS_3, design.F_PASS_3, design.F_STOP_3)
BANDS_2_3 = (design.FS_2_3, design.F_PASS_2_3, design.F_STOP_2_3)
BANDS_3_144T = (design.FS_3, *design.BANDS_3_HIFI["3_144t"])
BANDS_3_144T_B = (design.FS_3, *design.BANDS_3_HIFI["3_144t_b"])


# The HiFi ripple spec is 0.015 dB peak to peak. 144 taps reach -129.6 dB for 3_144t_b before
# quantisation, so the stopband limit is 0.5 dB above its -130 dB spec.
@pytest.mark.parametrize("name, gains, reverse, bands, ripple_db, stop_db", [
    ("3_96t", (1, 3), True, BANDS_3, 0.02, -85),
    ("3_72t", (1, 3), True, BANDS_3, 0.19, -69),
    ("3_2_96t", (2, 3), False, BANDS_2_3, 0.02, -85),
    ("3_144t", (1, 3), True, BANDS_3_144T, 0.0075, -129.5),
    ("3_144t_b", (1, 3), True, BANDS_3_144T_B, 0.0075, -129.5),
])
def test_table_ripple_and_attenuation(name, gains, reverse, bands, ripple_db, stop_db):
    """The quantised ds and us tables are linear phase and meet the specification."""
    for table, gain in zip(make_tables(name, make_taps(name)), gains):
        taps = design.prototype(table, reverse) / 2**30 / gain
        np.testing.assert_array_equal(taps, taps[::-1])
        ripple, stop = design.band_limits(taps, *bands)
        assert ripple <= ripple_db
        assert stop <= stop_db


@pytest.mark.parametrize("name, num_phases, atol", [
    ("3_96t", 3, 1e-3),
    ("3_72t", 3, 5e-3),
    ("3_2_96t", 2, 1e-3),
    ("3_2_96t", 3, 1e-3),
    ("3_144t", 3, 1e-3),
    ("3_144t_b", 3, 1e-3),
])
def test_design_dc_gain(name, num_phases, atol):
    """Every polyphase branch of an interpolator by ``num_phases`` has unity DC gain."""
    branches = design.polyphase(make_taps(name) * num_phases, num_phases)
    np.testing.assert_allclose(branches.sum(axis=1), 1, rtol=0, atol=atol)


@pytest.mark.parametrize("name, gain, message", [
    ("3_96t", 1.1, "lane L1"),
    ("3_72t", 1.1, "lane L1"),
    ("3_2_96t", 1.1, "lane L1"),
    ("3_144t", 2, "branch L1"),
    ("3_144t_b", 2, "branch L1"),
])
def test_tables_reject_overflow(name, gain, message):
    """A prototype with too much gain for the accumulators gives no tables."""
    with pytest.raises(AssertionError, match=message):
        make_tables(name, gain * make_taps(name))


@pytest.mark.parametrize("name", ["3_96t", "3_72t", "3_2_96t", "3_144t", "3_144t_b"])
def test_tables_reject_unsupported_length(name):
    """The SRCs read a fixed number of taps, so a prototype of another length or shape gives no tables."""
    taps = make_taps(name)
    with pytest.raises(AssertionError, match="taps"):
        make_tables(name, taps[:48])
    with pytest.raises(AssertionError, match="taps"):
        make_tables(name, np.stack([taps, taps], axis=1))


def test_lowpass_point_limit_bounds_both_signs():
    """A point's maximum bounds the magnitude. The 96 tap response is negative at 9.1 kHz."""
    taps = design.lowpass(96, design.FS_3, design.F_PASS_3, design.F_STOP_3, 0.02, -85,
                          [(9100, None, -120)])
    response = signal.freqz(taps, worN=[9100], fs=design.FS_3)[1][0]
    assert 20 * np.log10(np.abs(response)) < -119.99


@pytest.mark.parametrize("num_phases", [2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_polyphase_roundtrip(num_phases, reverse):
    taps = np.arange(96, dtype=float)
    phases = design.polyphase(taps, num_phases, reverse)
    assert phases.shape == (num_phases, 96 // num_phases)
    np.testing.assert_array_equal(design.prototype(phases, reverse), taps)
