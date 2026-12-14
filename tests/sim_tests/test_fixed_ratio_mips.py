# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Measure the thread cycles per call of the fixed ratio SRC APIs."""

import re
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

from utils import usage_tables
from utils.src_test_utils import build_firmware_xcommon_cmake


APP = Path(__file__).parent / "fixed_ratio_mips_test"
REFERENCE_HZ = 100_000_000
# A logical core issues at most one instruction every five core clocks.
ISSUE_SLOTS = 5
# Architecture: (build config, core clock in Hz)
ARCHITECTURES = {
    "xs2a": ("xs2", 500_000_000),
    "xs3a": ("xs3", 600_000_000),
}
RESULT_RE = re.compile(
    r"^fixed_ratio_mips (\w+) (\w+) (\d+) (\d+)\r?$", re.MULTILINE)


def parse_cycles(output, core_hz):
    """Convert the firmware's timer ticks into {(suite, call): cycles}."""
    cycles = {}
    for suite, name, ticks, reps in RESULT_RE.findall(output):
        assert (suite, name) not in cycles, f"duplicate result for {name}"
        cycles[suite, name] = (
            Decimal(ticks) * core_hz / REFERENCE_HZ / ISSUE_SLOTS / int(reps)
        )
    return cycles


@pytest.mark.prepare
def test_fixed_ratio_mips_prepare():
    build_firmware_xcommon_cmake(APP)


@pytest.mark.main
@pytest.mark.parametrize("architecture", ARCHITECTURES)
def test_fixed_ratio_mips(architecture, request):
    """Check the cycles per API call against the committed reference."""
    config, core_hz = ARCHITECTURES[architecture]
    xe = APP / "bin" / config / f"fixed_ratio_mips_test_{config}.xe"

    result = subprocess.run(
        ["xsim", str(xe)], capture_output=True, text=True, timeout=600
    )
    assert result.returncode == 0, result.stdout + result.stderr
    cycles = parse_cycles(result.stdout, core_hz)
    expected = usage_tables.FIXED_RATIO_CALLS[architecture]
    assert set(cycles) == expected, (
        f"missing {sorted(expected - set(cycles))}, "
        f"unexpected {sorted(set(cycles) - expected)}\n{result.stdout}"
    )
    for name, value in cycles.items():
        assert value > 0, f"{name}: {value} cycles"

    errors = []
    for (suite, name), value in cycles.items():
        value = float(round(value, 2))
        usage_tables.record_mips(request, suite, architecture, name, value)
        errors.append(usage_tables.mips_error(
            request, suite, architecture, name, value,
            usage_tables.CYCLES_TOLERANCE,
        ))
    errors = [error for error in errors if error]
    assert not errors, "\n".join(errors)
