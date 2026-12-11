# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""Common base for the block-based voice SRC models."""
import numpy as np


class src_block:
    """
    Base class for a synchronous SRC that consumes ``n_in`` samples and
    produces ``n_out`` samples per call, like the C API.

    Subclasses implement ``table()``, ``reset_state()`` and ``process_block()`` in
    float arithmetic. A fixed-point model overrides ``dtype`` and ``dot()``, and
    saturates the result of ``process()`` if the hardware does.
    """

    n_in = 1
    n_out = 1
    dtype = np.float64

    def __init__(self, taps=None, coefs=None):
        """Build from prototype ``taps`` (default: the library design) or a ``coefs`` table."""
        if coefs is None:
            coefs = self.table(taps)
        self.coefs = np.asarray(coefs, dtype=self.dtype)
        self.reset_state()

    @classmethod
    def table(cls, taps=None):
        """Polyphase table in the layout the C function takes."""
        raise NotImplementedError

    def reset_state(self):
        raise NotImplementedError

    def process_block(self, samples):
        """Process ``n_in`` samples and return ``n_out`` samples."""
        raise NotImplementedError

    def dot(self, state, coefs):
        """Sum of one branch."""
        return np.dot(state, coefs)

    def process(self, sig):
        """Process a whole signal. Samples after the last whole block are dropped."""
        sig = np.asarray(sig, dtype=self.dtype)
        n_blocks = len(sig) // self.n_in
        out = np.zeros(n_blocks * self.n_out, dtype=self.dtype)
        for b in range(n_blocks):
            out[b * self.n_out:(b + 1) * self.n_out] = \
                self.process_block(sig[b * self.n_in:(b + 1) * self.n_in])
        return out


def push(state, sample):
    """Shift ``state`` right by one and insert ``sample`` at index 0 (newest first)."""
    state[1:] = state[:-1]
    state[0] = sample
