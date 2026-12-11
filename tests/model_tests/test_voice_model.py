# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests for the voice SRC Python models (lib_src.voice). These run on the host
only. The C implementations are tested against these models in sim_tests.
"""
import numpy as np
import pytest

from lib_src.headroom import INT32_MAX, INT32_MIN
from lib_src.voice import design, ff3, rat, vpu
from utils import stimulus


def resample_ref(x, taps, up, down, offset):
    """
    Reference rational resampler: zero-stuff by ``up``, filter with ``taps``
    scaled by ``up``, keep every ``down``-th sample starting at ``offset``.
    """
    u = np.zeros(len(x) * up)
    u[::up] = x
    y = up * np.convolve(u, taps)[:len(u)]
    return y[offset::down]


# (model class, taps, up, down, offset into the reference output)
MODELS = {
    "ff3_ds_96t": (ff3.ff3_ds, design.ff3_kaiser(96), 1, 3, 2),
    "ff3_us_96t": (ff3.ff3_us, design.ff3_kaiser(96), 3, 1, 0),
    "ff3_ds_72t": (ff3.ff3_ds, design.ff3_kaiser(72), 1, 3, 2),
    "ff3_us_72t": (ff3.ff3_us, design.ff3_kaiser(72), 3, 1, 0),
    "ff3_ds_legacy": (ff3.ff3_ds, design.ff3_legacy_remez(), 1, 3, 2),
    "ff3_us_legacy": (ff3.ff3_us, design.ff3_legacy_remez(), 3, 1, 0),
    "rat_2_3_ds": (rat.rat_2_3_ds, design.rat_kaiser(), 2, 3, 2),
    "rat_3_2_us": (rat.rat_3_2_us, design.rat_kaiser(), 3, 2, 0),
}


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


@pytest.mark.parametrize("name", MODELS.keys())
def test_model_matches_reference(name):
    cls, taps, up, down, offset = MODELS[name]
    model = cls(taps)
    rng = np.random.default_rng(0)
    x = rng.uniform(-0.5, 0.5, model.n_in * 200)

    y = model.process(x)
    y_ref = resample_ref(x, taps, up, down, offset)

    assert len(y) == len(x) * model.n_out // model.n_in
    np.testing.assert_allclose(y, y_ref, rtol=0, atol=1e-12)


@pytest.mark.parametrize("name", MODELS.keys())
def test_model_reset_state(name):
    cls, taps, *_ = MODELS[name]
    model = cls(taps)
    x = np.random.default_rng(1).uniform(-0.5, 0.5, model.n_in * 50)
    y0 = model.process(x)
    model.reset_state()
    np.testing.assert_array_equal(model.process(x), y0)


@pytest.mark.parametrize("name", [n for n in MODELS if "legacy" not in n])
def test_model_dc_gain(name):
    cls, taps, *_ = MODELS[name]
    model = cls(taps)
    y = model.process(np.full(model.n_in * 100, 0.5))
    # once the filter has settled, every output phase must have unity gain
    settled = y[len(taps):]
    np.testing.assert_allclose(settled, 0.5, rtol=0, atol=0.5 * 1e-3)


# (VPU model class, absolute-level table, full-scale fs/4 input that saturates it)
VPU_MODELS = {
    "ff3_ds": (vpu.ff3_ds, lambda: design.ff3_table(True), lambda: stimulus.fs4_downsampler(3, 960)),
    "ff3_us": (vpu.ff3_us, lambda: design.ff3_table(True), lambda: stimulus.fs4_upsampler(320)),
    "rat_2_3_ds": (vpu.rat_2_3_ds, lambda: design.rat_tables(True)[0],
                   lambda: stimulus.fs4_downsampler(3, 960)),
    "rat_3_2_us": (vpu.rat_3_2_us, lambda: design.rat_tables(True)[1],
                   lambda: stimulus.fs4_upsampler(320)),
}


@pytest.mark.parametrize("name", VPU_MODELS.keys())
def test_vpu_model_needs_integer_table(name):
    """A VPU model takes only the integer Q30 table the C function takes."""
    cls, table, _ = VPU_MODELS[name]
    with pytest.raises(TypeError):
        cls()
    with pytest.raises(TypeError):
        cls(coefs=table() / 2**30)


@pytest.mark.parametrize("name", VPU_MODELS.keys())
def test_vpu_model_block_saturates(name):
    """process_block saturates like the C wrappers, not only process."""
    cls, table, stim = VPU_MODELS[name]
    model = cls(coefs=table())
    x = stim()
    out = np.concatenate([model.process_block(x[i:i + model.n_in]) for i in range(0, len(x), model.n_in)])
    assert out.max() == INT32_MAX and out.min() == INT32_MIN


def test_vpu_model_rejects_lane_overflow():
    """A full-scale input matched to a lane with L1 >= 1 overflows the kernels' 32-bit lane sum."""
    table = (design.rat_tables(True)[1] * 1.1).astype(np.int64)
    model = vpu.rat_3_2_us(coefs=table)
    branch = table[0]
    model.dot(np.where(branch < 0, INT32_MIN, INT32_MAX) // 2, branch)
    with pytest.raises(AssertionError, match="lane overflows"):
        model.dot(np.where(branch < 0, INT32_MIN, INT32_MAX), branch)
