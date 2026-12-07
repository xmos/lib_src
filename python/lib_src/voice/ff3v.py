# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Bit-exact fixed-point models of the deprecated fixed factor of 3 voice SRCs
(src_ds3_voice / src_us3_voice).

``coefs`` is the dict returned by ``design.legacy_ff3v_coefs``. Inputs and outputs
are int32 arrays.
"""
import numpy as np

from . import design

NUM_PHASES = design.LEGACY_FF3V_NUM_PHASES


def output_stage(acc, comp, comp_q):
    """
    Final stage of the src_ds3_voice/src_us3_voice functions: take bits [62:31] of
    the 64-bit accumulator, multiply by comp and shift right by comp_q with saturation.
    """
    r = (acc >> 31).astype(np.int64)
    r = np.array([int(x) * comp for x in r], dtype=object)
    lim = 1 << (31 + comp_q)
    r = np.clip(r, -lim, lim - 1)
    return np.array([x >> comp_q for x in r], dtype=np.int32)


def ds3(sig48k, coefs):
    """Model of the src_ds3_voice_add_sample/add_final_sample sequence (48 -> 16 kHz)."""
    acc = np.convolve(np.asarray(sig48k).astype(np.int64), coefs["coefs_debug"].astype(np.int64))
    # Each output is computed when the last of its three input samples arrives
    acc = acc[NUM_PHASES - 1:len(sig48k):NUM_PHASES]
    return output_stage(acc, coefs["comp_ds"], coefs["comp_q_ds"])


def us3(sig16k, coefs):
    """Model of the src_us3_voice_input_sample/get_next_sample sequence (16 -> 48 kHz)."""
    stuffed = np.zeros(len(sig16k) * NUM_PHASES, np.int64)
    stuffed[0::NUM_PHASES] = sig16k
    acc = np.convolve(stuffed, coefs["coefs_debug"].astype(np.int64))[:len(stuffed)]
    return output_stage(acc, coefs["comp_us"], coefs["comp_q_us"])
