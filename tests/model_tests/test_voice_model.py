# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests for the voice SRC filter designs (lib_src.voice.design). These run on the host only.
"""
import numpy as np
import pytest

from lib_src.voice import design


@pytest.mark.parametrize("num_taps", [72, 96])
def test_design_3_kaiser_meets_spec(num_taps):
    design.check_response(design.kaiser_3(num_taps, check=False), design.FS_3,
                          design.response_bounds_3(num_taps))


def test_design_2_3_kaiser_meets_spec():
    design.check_response(design.kaiser_2_3(check=False), design.FS_2_3,
                          design.RESPONSE_BOUNDS_2_3)


@pytest.mark.parametrize("num_phases", [2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_polyphase_roundtrip(num_phases, reverse):
    taps = np.arange(96, dtype=float)
    phases = design.polyphase(taps, num_phases, reverse)
    assert phases.shape == (num_phases, 96 // num_phases)
    np.testing.assert_array_equal(design.prototype(phases, reverse), taps)


@pytest.mark.parametrize("taps,num_phases", [(design.kaiser_3(96), 3), (design.kaiser_3(72), 3),
                                             (design.kaiser_2_3(), 2), (design.kaiser_2_3(), 3)],
                         ids=["3_96t_kaiser", "3_72t_kaiser", "ds_2_3_96t_kaiser", "us_3_2_96t_kaiser"])
def test_design_dc_gain(taps, num_phases):
    """Every polyphase branch of an interpolator by ``num_phases`` has unity DC gain."""
    branches = design.polyphase(np.asarray(taps) * num_phases, num_phases)
    np.testing.assert_allclose(branches.sum(axis=1), 1, rtol=0, atol=1e-3)
