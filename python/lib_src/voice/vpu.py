# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Bit-exact host models of the XS3 VPU voice SRCs (src_poly.h): the ff3 and rat models
with VPU arithmetic.

Each Q30 coefficient times Q31 sample is rounded to Q31 by vlmaccr (add 2^29, shift right
by 30); the rounded products are summed exactly, an x3 upsampling gain is applied where the
wrapper applies it, and the result saturates to [INT32_MIN, INT32_MAX] in C.
Build each model with ``coefs=`` the Q30 table the C function takes. Inputs and outputs are int.
"""
import numpy as np

from ..headroom import INT32_MAX, INT32_MIN
from . import ff3, rat


class vlmaccr:
    """VPU arithmetic for an ff3 or rat model."""

    dtype = np.int64

    def __init__(self, coefs):
        """``coefs`` is the integer Q30 table the C function takes."""
        coefs = np.asarray(coefs)
        if not np.issubdtype(coefs.dtype, np.integer):
            raise TypeError(f"coefs must be an integer Q30 table, not {coefs.dtype}")
        super().__init__(coefs=coefs)

    def dot(self, state, coefs):
        return ((state * coefs + (1 << 29)) >> 30).sum()

    def process_block(self, samples):
        return np.clip(super().process_block(samples), INT32_MIN, INT32_MAX)


class ff3_ds(vlmaccr, ff3.ff3_ds):
    """src_ff3_72t_ds / src_ff3_96t_ds."""


class ff3_us(vlmaccr, ff3.ff3_us):
    """src_ff3_72t_us / src_ff3_96t_us."""


class rat_2_3_ds(vlmaccr, rat.rat_2_3_ds):
    """src_rat_2_3_96t_ds."""


class rat_3_2_us(vlmaccr, rat.rat_3_2_us):
    """src_rat_3_2_96t_us."""
