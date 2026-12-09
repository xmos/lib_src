# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Bit-exact models of the src_ds3_voice and src_us3_voice assembly
(lib_src/src/fixed_factor_of_3_voice), in integer arithmetic.

The models take the ``[3][24]`` reversed-phase Q30 tables that the C functions take
(``design.ff3v_tables``), not the natural-order taps of the exact reference. Like the
assembly, they accumulate in a 64-bit register that wraps, carry the downsampler's
partial sum between the three calls, add 2**29 to round, then saturate with lsats and
extract with lextract at bit 30.
"""
import numpy as np

from . import design
from .ff3 import ff3_ds, ff3_us
from .model import push

Q = 30
ROUND = 1 << (Q - 1)


def wrap64(acc):
    """``acc`` wrapped to a signed 64-bit register, as maccs leaves it."""
    return ((int(acc) + 2**63) % 2**64) - 2**63


def lsats_lextract(acc, q=Q):
    """lsats then lextract at bit ``q``: clamp to the range whose bits [q+31:q] hold it, then
    extract those bits, sign-extended as src_ds3_voice_add_final_sample returns them."""
    limit = 1 << (q + 31)
    return min(max(wrap64(acc), -limit), limit - 1) >> q


class _ff3v:
    dtype = object
    kind = None

    @classmethod
    def table(cls, taps=None):
        """The headroom table of the library design, or the unity-gain table of ``taps``."""
        if taps is None:
            return design.ff3v_tables()[cls.kind]
        return design.legacy_ff3v_coefs(taps)[cls.kind]

    def dot(self, state, coefs):
        return wrap64(np.dot(state, coefs))


class ff3v_ds(_ff3v, ff3_ds):
    """src_ds3_voice_add_sample (phases 0 and 1) then src_ds3_voice_add_final_sample (phase 2).
    Each phase has its own delay line."""

    kind = "ds"

    def process_block(self, samples):
        partial = super().process_block(samples)[0]
        return [lsats_lextract(partial + ROUND)]


class ff3v_us(_ff3v, ff3_us):
    """src_us3_voice_input_sample (phase 2) then src_us3_voice_get_next_sample (phases 1, 0).
    The x3 upsampling gain is in the table."""

    kind = "us"

    def process_block(self, samples):
        push(self.state, samples[0])
        return [lsats_lextract(ROUND + self.dot(self.state, self.coefs[self.num_phases - 1 - m]))
                for m in range(self.num_phases)]
