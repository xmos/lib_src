# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Spec tests (filter scaling and saturation contract) on the bit-exact host models.

Each filter is an adapter giving its model, the exact reference (utils.spec_ref) using
the same integer coefficients, its polyphase branches and its rates (up by ``up``, then
down by ``down``). Every test runs with both coefficient sets. Known spec bugs not yet
fixed are strict xfails.
"""
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pytest
from scipy import signal

from lib_src import headroom
from lib_src.voice import design, vpu
from utils import spec_ref, stimulus

SETS = ["abs", "hr"]


@dataclass
class Filter:
    name: str
    up: int
    down: int
    fs_in: int
    run: Callable             # (set, x) -> y
    ref: Callable             # (set, x) -> y
    branches: Callable        # (set) -> list of branch tap arrays in delay order
    taps_float: Callable      # (set) -> prototype at the up rate, xup gain included
    clamp: tuple = spec_ref.ASYMM_CLAMP
    tol: int = 1              # LSB: 1 on CPU engines, the per-product rounding bound on the VPU
    xfail: dict = None        # test name -> reason
    exact: Callable = None    # (set, x) -> unrounded float output (spec_ref clamp=None); None skips the noise test
    dc_tol: int = 0           # LSB allowed against the rounded DC reference

    @property
    def fs_out(self):
        return self.fs_in * self.up // self.down


FF3_TABLE = {s: design.ff3_table(s == "abs").astype(np.int64) for s in SETS}
RAT_TABLE = {s: dict(zip(("ds", "us"), (t.astype(np.int64) for t in design.rat_tables(s == "abs"))))
             for s in SETS}


def ff3_h(s):
    return design.prototype(FF3_TABLE[s], reverse=True)


def rat_h(s, which):
    return design.prototype(RAT_TABLE[s][which])


def vpu_tol(taps_per_output, gain=1):
    """Each vlmaccr product rounds by up to half an LSB, then the xN gain multiplies the error."""
    return int(np.ceil(gain * taps_per_output / 2)) + 1


# References with the same integer taps; clamp=None gives the unrounded output
def ff3_ds_ref(s, x, clamp=spec_ref.ASYMM_CLAMP):
    return spec_ref.decimate(x, ff3_h(s), 3, 30, phase=2, clamp=clamp)


def ff3_us_ref(s, x, clamp=spec_ref.ASYMM_CLAMP):
    return spec_ref.interpolate(x, 3 * ff3_h(s), 3, 30, clamp=clamp)


def rat_ds_ref(s, x, clamp=spec_ref.ASYMM_CLAMP):
    return spec_ref.resample(x, rat_h(s, "ds"), 2, 3, 30, phase=2, clamp=clamp)


def rat_us_ref(s, x, clamp=spec_ref.ASYMM_CLAMP):
    return spec_ref.resample(x, rat_h(s, "us"), 3, 2, 30, clamp=clamp)


# A +-1 LSB DC input rounds every vlmaccr product to zero, so VPU DC can be 1 LSB off
VPU_DC_TOL = 1

FILTERS = [
    Filter("vpu_ff3_ds", 1, 3, 48000,
           run=lambda s, x: vpu.ff3_ds(coefs=FF3_TABLE[s]).process(x),
           ref=ff3_ds_ref,
           branches=lambda s: [ff3_h(s)],
           taps_float=lambda s: ff3_h(s) / 2**30,
           clamp=spec_ref.ASYMM_CLAMP, tol=vpu_tol(96),
           exact=lambda s, x: ff3_ds_ref(s, x, None), dc_tol=VPU_DC_TOL),
    Filter("vpu_ff3_us", 3, 1, 16000,
           run=lambda s, x: vpu.ff3_us(coefs=FF3_TABLE[s]).process(x),
           ref=ff3_us_ref,
           branches=lambda s: [3 * ff3_h(s)[p::3] for p in range(3)],
           taps_float=lambda s: 3 * ff3_h(s) / 2**30,
           clamp=spec_ref.ASYMM_CLAMP, tol=vpu_tol(32, 3),
           exact=lambda s, x: ff3_us_ref(s, x, None), dc_tol=VPU_DC_TOL),
    Filter("vpu_rat_ds", 2, 3, 48000,
           run=lambda s, x: vpu.rat_2_3_ds(coefs=RAT_TABLE[s]["ds"]).process(x),
           ref=rat_ds_ref,
           branches=lambda s: list(RAT_TABLE[s]["ds"]),
           taps_float=lambda s: rat_h(s, "ds") / 2**30,
           clamp=spec_ref.ASYMM_CLAMP, tol=vpu_tol(48),
           exact=lambda s, x: rat_ds_ref(s, x, None), dc_tol=VPU_DC_TOL),
    Filter("vpu_rat_us", 3, 2, 32000,
           run=lambda s, x: vpu.rat_3_2_us(coefs=RAT_TABLE[s]["us"]).process(x),
           ref=rat_us_ref,
           branches=lambda s: list(RAT_TABLE[s]["us"]),
           taps_float=lambda s: rat_h(s, "us") / 2**30,
           clamp=spec_ref.ASYMM_CLAMP, tol=vpu_tol(32),
           exact=lambda s, x: rat_us_ref(s, x, None), dc_tol=VPU_DC_TOL),
]


def params(test):
    out = []
    for f in FILTERS:
        for s in SETS:
            marks = []
            if f.xfail and test in f.xfail:
                marks.append(pytest.mark.xfail(strict=True, reason=f.xfail[test]))
            out.append(pytest.param(f, s, id=f"{f.name}-{s}", marks=marks))
    return out


@pytest.mark.parametrize("f,s", params("adversarial"))
def test_adversarial(f, s):
    """Every branch at its largest magnitude: clamped reference within tolerance, no sign flips.

    Each burst is tried at every input alignment so it lines up with each output phase.
    """
    for taps in f.branches(s):
        for sign in (1, -1):
            for shift in range(f.down):
                x = sign * stimulus.adversarial(taps, pad=len(taps) + shift)
                x = x[:len(x) - len(x) % f.down]
                y, r = spec_ref.trim(f.run(s, x), f.ref(s, x))
                assert spec_ref.sign_flips(y, r) == 0
                assert spec_ref.max_abs_error(y, r) <= f.tol


@pytest.mark.parametrize("f,s", params("recovery"))
def test_saturation_recovery(f, s):
    """Once the burst has left the delay lines, output equals a run of the sine alone."""
    taps = max(f.branches(s), key=lambda b: np.abs(b).sum())
    burst = stimulus.adversarial(taps, pad=0)
    burst = np.concatenate([burst, np.zeros((-len(burst)) % (f.up * f.down), np.int64)])
    y = f.run(s, stimulus.recovery(burst, 1000, f.fs_in, 4096))
    ref = f.run(s, stimulus.recovery(np.zeros_like(burst), 1000, f.fs_in, 4096))
    settle_in = len(burst) + len(f.taps_float(s)) // f.up + 1
    start = settle_in * f.up // f.down
    assert np.array_equal(y[start:], ref[start:])


@pytest.mark.parametrize("f,s", params("fs4"))
def test_fs4(f, s):
    """Set H: no output saturates. Set A: outputs saturate cleanly and never wrap."""
    n = 64 * len(f.taps_float(s))
    n -= n % (f.up * f.down)
    x = stimulus.fs4_upsampler(n) if f.up > 1 else stimulus.fs4_downsampler(f.down, n)
    y, r = spec_ref.trim(f.run(s, x), f.ref(s, x))
    if s == "hr":
        assert np.abs(y[len(y) // 2:]).max() < headroom.INT32_MAX
    assert spec_ref.sign_flips(y, r) == 0
    assert spec_ref.max_abs_error(y, r) <= f.tol


@pytest.mark.parametrize("f,s", params("dc"))
def test_idle_and_dc(f, s):
    """Zero in gives exactly zero out; DC output matches the rounded reference within ``dc_tol``.

    CPU engines match exactly; the VPU rounds each product, so a small DC can differ.
    """
    n = 8 * len(f.taps_float(s))
    n -= n % (f.up * f.down)
    assert not np.any(f.run(s, stimulus.dc(0, n)))
    for level in stimulus.DC_LEVELS:
        x = stimulus.dc(level, n)
        y, r = spec_ref.trim(f.run(s, x), f.ref(s, x))
        assert spec_ref.max_abs_error(y, r) <= f.dc_tol, f"DC {level}"


NOISE_LIMIT_DBFS = -166.0


@pytest.mark.parametrize("f,s", params("noise"))
def test_arithmetic_noise(f, s):
    """Arithmetic noise of a 1 kHz -1 dBFS sine is below -166 dBFS (requirement 15).

    The noise is the output minus the unrounded reference with the same integer
    coefficients; its power is relative to a full-scale sine.
    """
    if f.exact is None:
        pytest.skip("no unrounded reference")
    n = 16000 - 16000 % (f.up * f.down)
    x = stimulus.sine(1000, f.fs_in, n, -1.0)
    y, r = spec_ref.trim(f.run(s, x), f.exact(s, x))
    err = np.asarray(y, dtype=np.float64) - r
    noise_dbfs = 10 * np.log10(np.mean(err**2) / (headroom.INT32_MAX**2 / 2))
    assert noise_dbfs < NOISE_LIMIT_DBFS, f"arithmetic noise {noise_dbfs:.1f} dBFS"


def response_db(h_up, f):
    _, r = signal.freqz(h_up / f.up, worN=[2 * np.pi * 1000 / (f.fs_in * f.up)])
    return 20 * np.log10(np.abs(r[0]))


@pytest.mark.parametrize("f,s", params("level"))
def test_passband_level(f, s):
    """A 1 kHz -6 dBFS sine comes out at the filter's quantised response, within 0.05 dB.

    Set A is 0 dB within the design ripple; Set H is the Set A level scaled by the headroom gain.
    """
    dbfs = -6.0
    y = f.run(s, stimulus.sine(1000, f.fs_in, 16000 - 16000 % (f.up * f.down), dbfs))
    level_db = stimulus.sine_level_dbfs(y[len(y) // 4:], 1000, f.fs_out) - dbfs
    assert abs(level_db - response_db(f.taps_float(s), f)) < 0.05
    h_abs = f.taps_float("abs") / f.up
    if s == "abs":
        ripple_db = 20 * np.log10(headroom.peak_gain(h_abs))
        assert abs(level_db) <= max(ripple_db, 0.05) + 0.05
    else:
        g = headroom.headroom_gain(headroom.peak_gain(h_abs))
        assert abs(level_db - (response_db(f.taps_float("abs"), f) + 20 * np.log10(g))) < 0.05
