# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Models of the rational factor 3/2 voice SRCs (src_rat_2_3_96t_ds and
src_rat_3_2_96t_us), in float arithmetic unless a subclass overrides it.

The models follow the structure of ``src_poly.h``: a single newest-first state
shared by all phases, and ``phases[p][t] = taps[t * num_phases + p]``. As in the
C tables, the gain that restores the energy lost by zero-stuffing is in the coefficients.
"""
import numpy as np

from . import design
from .model import src_block, push


class _rat(src_block):
    num_phases = None

    @classmethod
    def table(cls, taps=None):
        if taps is None:
            taps = design.rat_kaiser()
        return design.polyphase(np.asarray(taps) * cls.num_phases, cls.num_phases)

    def reset_state(self):
        self.state = np.zeros(self.coefs.shape[1], self.dtype)


class rat_2_3_ds(_rat):
    """Resample by 2/3 (48 -> 32 kHz). Three samples in, two samples out per block."""

    n_in = 3
    n_out = 2
    num_phases = design.RAT_NUM_PHASES_DS

    def process_block(self, samples):
        push(self.state, samples[0])
        push(self.state, samples[1])
        out0 = self.dot(self.state, self.coefs[0])
        push(self.state, samples[2])
        out1 = self.dot(self.state, self.coefs[1])
        return [out0, out1]


class rat_3_2_us(_rat):
    """Resample by 3/2 (32 -> 48 kHz). Two samples in, three samples out per block."""

    n_in = 2
    n_out = 3
    num_phases = design.RAT_NUM_PHASES_US

    def process_block(self, samples):
        push(self.state, samples[0])
        out0 = self.dot(self.state, self.coefs[0])
        out1 = self.dot(self.state, self.coefs[2])
        push(self.state, samples[1])
        out2 = self.dot(self.state, self.coefs[1])
        return [out0, out1, out2]
