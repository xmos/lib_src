# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Reference for the SSRC: its filter cascade (sFiltersIDs in src_mrhf_ssrc.c) through utils.ref_model.

F1 and F2 upsample by 2, downsample by 2 or filter at the same rate. F3 is a polyphase filter of
N phases that steps ``step`` phases per output: up N, down ``step``. The Q31 tables are read from
multirate_hifi/FilterData; a polyphase table holds its phases last first.
"""
import numpy as np

from lib_src import coefs
from utils import ref_model

FILTER_DATA = coefs.SRC_DIR / "multirate_hifi" / "FilterData"
RATES = (44100, 48000, 88200, 96000, 176400, 192000)

# FIR filters: (table, up, down)
FIR = {
    "BL": ("BL.dat", 1, 2),
    "BL9644": ("BL9644.dat", 1, 1),
    "BL8848": ("BL8848.dat", 1, 1),
    "BL19288": ("BL19288.dat", 1, 1),
    "BL17696": ("BL17696.dat", 1, 1),
    "UP": ("UP.dat", 2, 1),
    "UP4844": ("UP4844.dat", 2, 1),
    "UPF": ("UPF.dat", 2, 1),
    "UP192176": ("UP192176.dat", 2, 1),
    "DS": ("DS.dat", 1, 2),
    "OS": ("OS.dat", 2, 1),
}
# Polyphase filters: (table, phases)
PPFIR = {"HS294": ("HS294.dat", 147), "HS320": ("HS320.dat", 160)}

# (F1, F2, F3, F3 phase step) by [input rate][output rate]
STAGES = [
    [(None, None, None, 0), ("UP", None, "HS320", 294), ("UP", None, None, 0),
     ("UP", None, "HS320", 147), ("UP", "OS", None, 0), ("UP", "OS", "HS320", 147)],
    [("UP4844", None, "HS294", 320), (None, None, None, 0), ("UP", None, "HS294", 160),
     ("UP", None, None, 0), ("UP", "OS", "HS294", 160), ("UP", "OS", None, 0)],
    [("BL", None, None, 0), ("BL8848", None, "HS320", 294), (None, None, None, 0),
     ("UP", None, "HS320", 294), ("UP", None, None, 0), ("UP", None, "HS320", 147)],
    [("BL9644", None, "HS294", 320), ("BL", None, None, 0), ("UP4844", None, "HS294", 320),
     (None, None, None, 0), ("UP", None, "HS294", 160), ("UP", None, None, 0)],
    [("DS", "BL", None, 0), ("DS", "BL8848", "HS320", 294), ("BL", None, None, 0),
     ("BL17696", None, "HS320", 294), (None, None, None, 0), ("UPF", None, "HS320", 294)],
    [("DS", "BL9644", "HS294", 320), ("DS", "BL", None, 0), ("BL19288", None, "HS294", 320),
     ("BL", None, None, 0), ("UP192176", None, "HS294", 320), (None, None, None, 0)],
]


def stages(fs_in, fs_out):
    """The names of the filters used from ``fs_in`` to ``fs_out``, in order."""
    return [s for s in STAGES[RATES.index(fs_in)][RATES.index(fs_out)][:3] if s]


def resample(x, fs_in, fs_out):
    """The SSRC output for input ``x``, unrounded, each stage clipped to int32."""
    f1, f2, f3, step = STAGES[RATES.index(fs_in)][RATES.index(fs_out)]
    y = np.asarray(x, dtype=np.float64)
    for name in (f1, f2):
        if name:
            table, up, down = FIR[name]
            # A decimator by 2 outputs the full-rate sum at the second of its two inputs
            y = ref_model.resample(y, coefs.read_taps(FILTER_DATA / table) / 2**31, up, down,
                                   phase=down - 1)
    if f3:
        table, phases = PPFIR[f3]
        h = coefs.read_taps(FILTER_DATA / table).reshape(phases, -1)[::-1].T.reshape(-1) / 2**31
        y = ref_model.resample(y, h, phases, step)
    return y
