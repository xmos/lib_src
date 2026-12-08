# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate and check every lib_src coefficient table, for both coefficient sets.

- Voice: ``lib_src.voice.generate`` writes the VPU ff3/rat and ff3v files.

``--check`` regenerates into a temporary tree, compares with the committed files and
checks the accumulator range and fs/4 peak of the VPU voice tables.

Examples::

    python -m lib_src.coefs
    python -m lib_src.coefs --check
"""
import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np

from . import headroom
from .voice import design, generate

SRC_DIR = Path(__file__).resolve().parents[2] / "lib_src" / "src"


def read_text(path):
    # newline="" keeps CRLF line endings intact
    with open(path, "r", newline="") as f:
        return f.read()


def generated_files():
    return [Path(p) for p in generate.LIBRARY_FILES]


def write_all(out_dir):
    generate.write_library_files(out_dir)


def check_voice():
    """VPU voice tables: the 40-bit vlmaccr accumulator limits a branch to L1 < 256 (Q30).

    The ff3 table is shared by the downsampler and upsampler, which applies x3 after the
    kernel, so its branches must also have L1 < 1.
    """
    ok = True
    for name, taps in (("ff3", design.ff3_kaiser()), ("rat", design.rat_kaiser())):
        for set_name, gain in (("abs", 1.0), ("hr", design.headroom_gain(taps))):
            scaled = taps * gain
            if name == "ff3":
                tables = {"": (design.ff3_coefs_q30(scaled), 3, 2**30)}
            else:
                tables = {"_ds": (design.rat_ds_coefs_q30(scaled), 2, 2**38),
                          "_us": (design.rat_us_coefs_q30(scaled), 3, 2**38)}
            for suffix, (coefs, factor, limit) in tables.items():
                l1 = int(np.abs(coefs.astype(np.int64)).sum(axis=1).max())
                good = l1 < limit
                msg = f"{name}{suffix}_{set_name:3s} Q30 branch L1={l1 / 2**30:.3f}"
                if set_name == "hr":
                    peak = headroom.worst_case_sine_peak(design.to_fixed(scaled * factor, 31), factor)
                    good &= peak < 1.0
                    msg += f" fs/4_peak={peak:.4f}"
                ok &= good
                print(f"{msg} {'ok' if good else 'FAIL'}")
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate lib_src coefficient tables")
    parser.add_argument("--check", action="store_true",
                        help="verify the committed tables instead of writing them")
    args = parser.parse_args(argv)

    if not args.check:
        write_all(SRC_DIR)
        return 0

    stale = []
    with tempfile.TemporaryDirectory() as tmp:
        write_all(tmp)
        for rel in generated_files():
            gen = read_text(Path(tmp) / rel).replace("\r\n", "\n")
            com = SRC_DIR / rel
            if not com.exists() or read_text(com).replace("\r\n", "\n") != gen:
                stale.append(str(rel))
    for rel in stale:
        print(f"Out of date: {rel}")
    ok = check_voice()
    return 0 if ok and not stale else 1


if __name__ == "__main__":
    sys.exit(main())
