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
    """VPU voice tables: the static Q rules of ``design.check_ff3_table`` and ``check_rat_table``,
    which the generator also asserts."""
    ok = True
    for set_name in ("abs", "hr"):
        absolute = set_name == "abs"
        rat_ds, rat_us = design.rat_tables(absolute)
        checks = (("ff3", design.check_ff3_table, design.ff3_table(absolute)),
                  ("rat_ds", design.check_rat_table, rat_ds),
                  ("rat_us", design.check_rat_table, rat_us))
        for name, check, table in checks:
            msg = f"{name}_{set_name:3s} Q30"
            try:
                l1, peak = check(table, headroom_set=not absolute)
            except AssertionError as e:
                ok = False
                print(f"{msg} FAIL: {e}")
                continue
            msg += f" branch L1={l1:.3f}"
            if peak is not None:
                msg += f" fs/4_peak={peak:.4f}"
            print(f"{msg} ok")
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
