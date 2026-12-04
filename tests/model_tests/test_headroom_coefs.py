# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Check that the committed HiFi headroom coefficient tables (_hr.dat) match what
``python -m lib_src.headroom`` produces, and that they keep a full-scale sine below full scale.
"""
from lib_src import headroom


def test_committed_headroom_tables_match_generator():
    assert headroom.main(["--check"]) == 0
