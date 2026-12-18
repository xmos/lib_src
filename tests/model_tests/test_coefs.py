# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Check that every committed coefficient table matches ``python -m lib_src.coefs`` exactly.
"""
from lib_src import coefs, generate


def test_committed_coefs_match_generator():
    assert coefs.main(["--check"]) == 0


def test_every_coefficient_file_has_a_generator():
    generated = {coefs.SRC_DIR / path for path in generate.LIBRARY_FILES}
    assert generated == set(coefs.SRC_DIR.glob("**/coeffs_src_*"))
