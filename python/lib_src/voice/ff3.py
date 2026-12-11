# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Models of the fixed factor of 3 voice SRCs (src_ff3_96t_ds/us and the 72 tap
variants), in float arithmetic unless a subclass overrides it.

The models follow the structure of ``src_poly.h``: the prototype filter is
split into three phases in reversed order (see ``design.polyphase``) and the
state is kept newest-sample-first.
"""
import numpy as np

from . import design
from .model import src_block, push


class _ff3(src_block):
    num_phases = design.FF3_NUM_PHASES

    @staticmethod
    def table(taps=None):
        if taps is None:
            taps = design.ff3_kaiser()
        return design.polyphase(taps, design.FF3_NUM_PHASES, reverse=True)


class ff3_ds(_ff3):
    """Downsample by 3. Three samples in, one sample out per block."""

    n_in = 3
    n_out = 1

    def reset_state(self):
        self.state = np.zeros(self.coefs.shape, self.dtype)

    def process_block(self, samples):
        acc = 0
        for p in range(self.num_phases):
            push(self.state[p], samples[p])
            acc += self.dot(self.state[p], self.coefs[p])
        return [acc]


class ff3_us(_ff3):
    """Upsample by 3. One sample in, three samples out per block."""

    n_in = 1
    n_out = 3

    def reset_state(self):
        self.state = np.zeros(self.coefs.shape[1], self.dtype)

    def process_block(self, samples):
        push(self.state, samples[0])
        # Phases are stored in reversed order, so output m uses coefs[2 - m].
        # The gain of 3 restores the energy lost by zero-stuffing.
        return [self.dot(self.state, self.coefs[self.num_phases - 1 - m]) * self.num_phases
                for m in range(self.num_phases)]
