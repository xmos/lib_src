# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate and check every lib_src coefficient table, for both coefficient sets.

- Voice: ``lib_src.voice.generate`` writes the VPU ff3/rat and ff3v files.

``--check`` regenerates into a temporary tree and compares with the committed files.

Examples::

    python -m lib_src.coefs
    python -m lib_src.coefs --check
"""
import argparse
import sys
import tempfile
from pathlib import Path

from .voice import generate

SRC_DIR = Path(__file__).resolve().parents[2] / "lib_src" / "src"


def read_text(path):
    # newline="" keeps CRLF line endings intact
    with open(path, "r", newline="") as f:
        return f.read()


def generated_files():
    return [Path(p) for p in generate.LIBRARY_FILES]


def write_all(out_dir):
    generate.write_library_files(out_dir)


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
    return 0 if not stale else 1


if __name__ == "__main__":
    sys.exit(main())
