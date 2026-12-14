# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Check that every committed coefficient table matches ``python -m lib_src.coefs`` exactly,
and that each table meets the wrap rule.
"""
import numpy as np
import pytest

from lib_src import coefs
from lib_src.voice import design, generate


def test_committed_coefs_match_generator():
    assert coefs.main(["--check"]) == 0


@pytest.mark.parametrize("taps_per_phase", [32, 24])
def test_vpu_ff3_generator_checks_tables(tmp_path, taps_per_phase):
    """The generator asserts the static Q rules for the library (96t) and test (72t) ff3 tables."""
    generate.main(["ff3", "-o", str(tmp_path), "-ntp", str(taps_per_phase), "-n", "t"])
    assert (tmp_path / "t_coefs.c").is_file()


def test_vpu_table_check_rejects_bad_tables():
    """A shared ff3 branch with L1 >= 1 fails."""
    with pytest.raises(AssertionError, match="branch L1"):
        design.check_ff3_table(2 * design.ff3_table())


def test_vpu_table_check_rejects_lane_overflow():
    """A rat table whose branches pass but whose largest lane (every 8th tap) has L1 >= 1 fails."""
    table = design.rat_tables()[1]
    design.check_rat_table(table)
    with pytest.raises(AssertionError, match="lane L1"):
        design.check_rat_table((table * 1.1).astype(np.int64))
