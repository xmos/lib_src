# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Bit-exact host models of the XS3 VPU voice SRCs (src_poly.h): the ff3 and rat models
with VPU arithmetic.

Each Q30 coefficient times Q31 sample is rounded to Q31 by vlmacc (add 2^29, shift right
by 30) and added into one of 8 lanes (tap t into lane t % 8). The kernel sums the lanes from
their low 32 bits, so each lane must fit in int32; the model asserts it, and the table check
guarantees it for the library tables. An x3 upsampling gain is applied where the wrapper
applies it, and the result saturates to [INT32_MIN, INT32_MAX].
Build each model with ``coefs=`` the Q30 table the C function takes. Inputs and outputs are int.
"""
import numpy as np

from ..headroom import INT32_MAX, INT32_MIN
from . import design, ff3, rat


class vlmacc:
    """VPU arithmetic for an ff3 or rat model."""

    dtype = np.int64

    def __init__(self, coefs):
        """``coefs`` is the integer Q30 table the C function takes."""
        coefs = np.asarray(coefs)
        if not np.issubdtype(coefs.dtype, np.integer):
            raise TypeError(f"coefs must be an integer Q30 table, not {coefs.dtype}")
        super().__init__(coefs=coefs)

    def dot(self, state, coefs):
        lanes = ((state * coefs + (1 << 29)) >> 30).reshape(-1, design.VPU_LANES).sum(axis=0)
        assert lanes.min() >= INT32_MIN and lanes.max() <= INT32_MAX, f"VPU lane overflows int32: {lanes}"
        return lanes.sum()

    def process_block(self, samples):
        return np.clip(super().process_block(samples), INT32_MIN, INT32_MAX)


class ff3_ds(vlmacc, ff3.ff3_ds):
    """src_ff3_72t_ds / src_ff3_96t_ds."""


class ff3_us(vlmacc, ff3.ff3_us):
    """src_ff3_72t_us / src_ff3_96t_us."""


class rat_2_3_ds(vlmacc, rat.rat_2_3_ds):
    """src_rat_2_3_96t_ds."""


class rat_3_2_us(vlmacc, rat.rat_3_2_us):
    """src_rat_3_2_96t_us."""
