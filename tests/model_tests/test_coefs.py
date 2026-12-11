# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Check that every committed coefficient table matches ``python -m lib_src.coefs`` exactly,
for both coefficient sets, and that each table meets the headroom, fs/4 and wrap rules.
"""
from lib_src import coefs


def test_committed_coefs_match_generator():
    assert coefs.main(["--check"]) == 0
