# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests for the voice SRC filter designs (lib_src.voice.design). These run on the host only.
"""
import numpy as np
import pytest

from lib_src.voice import design


@pytest.mark.parametrize("num_taps", [72, 96])
def test_ff3_design_meets_spec(num_taps):
    design.check_response(design.ff3_kaiser(num_taps, check=False), design.FF3_FS,
                          design.ff3_response_bounds(num_taps))


def test_rat_design_meets_spec():
    design.check_response(design.rat_kaiser(check=False), design.RAT_FS,
                          design.RAT_RESPONSE_BOUNDS)


@pytest.mark.parametrize("num_phases", [2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_polyphase_roundtrip(num_phases, reverse):
    taps = np.arange(96, dtype=float)
    phases = design.polyphase(taps, num_phases, reverse)
    assert phases.shape == (num_phases, 96 // num_phases)
    np.testing.assert_array_equal(design.prototype(phases, reverse), taps)


@pytest.mark.parametrize("taps,num_phases", [(design.ff3_kaiser(96), 3), (design.ff3_kaiser(72), 3),
                                             (design.rat_kaiser(), 2), (design.rat_kaiser(), 3)],
                         ids=["ff3_96t", "ff3_72t", "rat_2", "rat_3"])
def test_design_dc_gain(taps, num_phases):
    """Every polyphase branch of an interpolator by ``num_phases`` has unity DC gain."""
    branches = design.polyphase(np.asarray(taps) * num_phases, num_phases)
    np.testing.assert_allclose(branches.sum(axis=1), 1, rtol=0, atol=1e-3)
