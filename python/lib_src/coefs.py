# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate and check every lib_src coefficient table.

``lib_src.generate`` writes the coeffs_src_* files of each filter. ``lib_src.design`` asserts that
the tables cannot overflow the implementations that use them.

``--check`` regenerates into a temporary tree and compares with the committed files.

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

from . import generate

SRC_DIR = Path(__file__).resolve().parents[2] / "lib_src" / "src"

INT_RE = re.compile(r"-?\d+")


def read_text(path):
    # newline="" keeps CRLF line endings intact
    with open(path, "r", newline="") as f:
        return f.read()


def read_taps(path):
    text = re.sub(r"//[^\r\n]*", "", read_text(path))
    return np.array([int(v) for v in INT_RE.findall(text)], dtype=np.int64)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate lib_src coefficient tables")
    parser.add_argument("--check", action="store_true",
                        help="verify the committed tables instead of writing them")
    args = parser.parse_args(argv)

    if not args.check:
        generate.write_library_files(SRC_DIR)
        return 0

    stale = []
    with tempfile.TemporaryDirectory() as tmp:
        generate.write_library_files(tmp)
        for rel in map(Path, generate.LIBRARY_FILES):
            gen = read_text(Path(tmp) / rel).replace("\r\n", "\n")
            com = SRC_DIR / rel
            if not com.exists() or read_text(com).replace("\r\n", "\n") != gen:
                stale.append(str(rel))
    for rel in stale:
        print(f"Out of date: {rel}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
