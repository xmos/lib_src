# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate and check every lib_src coefficient table.

- Voice: ``lib_src.voice.generate`` writes the coeffs_src_* files in fixed_ratio_voice.

``--check`` regenerates into a temporary tree, compares with the committed files and
checks the accumulator range of the VPU voice tables.

Examples::

    python -m lib_src.coefs
    python -m lib_src.coefs --check
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

from .voice import design, generate

SRC_DIR = Path(__file__).resolve().parents[2] / "lib_src" / "src"

INT_RE = re.compile(r"-?\d+")


def read_text(path):
    # newline="" keeps CRLF line endings intact
    with open(path, "r", newline="") as f:
        return f.read()


def read_taps(path):
    text = re.sub(r"//[^\r\n]*", "", read_text(path))
    return np.array([int(v) for v in INT_RE.findall(text)], dtype=np.int64)


def generated_files():
    return [Path(p) for p in generate.LIBRARY_FILES]


def write_all(out_dir):
    generate.write_library_files(out_dir)


def check_voice():
    """VPU voice tables: the static Q rules of ``design.check_table_3`` and ``check_table_2_3``,
    which the generator also asserts."""
    ok = True
    ds_2_3, us_3_2 = design.tables_2_3_kaiser()
    checks = (("3_96t_kaiser", design.check_table_3, design.table_3_kaiser()),
              ("3_72t_remez", design.check_table_3, design.table_3_72t_remez()["coeffs"]),
              ("3_2_96t_kaiser ds", design.check_table_2_3, ds_2_3),
              ("3_2_96t_kaiser us", design.check_table_2_3, us_3_2))
    for name, check, table in checks:
        try:
            l1 = check(table)
        except AssertionError as e:
            ok = False
            print(f"{name} Q30 FAIL: {e}")
            continue
        print(f"{name} Q30 branch L1={l1:.3f} ok")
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
