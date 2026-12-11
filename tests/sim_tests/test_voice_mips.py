# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Measure the thread cycles per call of the voice SRC APIs under xsim."""

import csv
import re
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

from utils.src_test_utils import build_firmware_xcommon_cmake


APP = Path(__file__).parent / "voice_mips_test"
REFERENCE_HZ = 100_000_000
# A logical core issues at most one instruction every five core clocks.
ISSUE_SLOTS = 5
# Architecture: (build config, core clock in Hz)
ARCHITECTURES = {
    "xs2a": ("xs2", 500_000_000),
    "xs3a": ("xs3", 600_000_000),
}
RESULT_RE = re.compile(r"^voice_mips (\w+) (\d+) (\d+)\r?$", re.MULTILINE)


def parse_cycles(output, core_hz):
    """Convert the firmware's reference timer ticks into cycles per call."""
    cycles = {}
    for name, ticks, reps in RESULT_RE.findall(output):
        assert name not in cycles, f"duplicate result for {name}"
        cycles[name] = (
            Decimal(ticks) * core_hz / REFERENCE_HZ / ISSUE_SLOTS / int(reps)
        )
    return cycles


@pytest.mark.prepare
def test_voice_mips_prepare():
    build_firmware_xcommon_cmake(APP)


@pytest.mark.main
@pytest.mark.parametrize("architecture", ARCHITECTURES)
def test_voice_mips(architecture):
    """Write mips_report_voice_<architecture>.csv with cycles per API call.

    generate_mips_usage.py checks the report lists every voice function.
    """
    report = Path(__file__).parent / f"mips_report_voice_{architecture}.csv"
    report.unlink(missing_ok=True)
    config, core_hz = ARCHITECTURES[architecture]
    xe = APP / "bin" / config / f"voice_mips_test_{config}.xe"

    result = subprocess.run(
        ["xsim", str(xe)], capture_output=True, text=True, timeout=600
    )
    assert result.returncode == 0, result.stdout + result.stderr
    cycles = parse_cycles(result.stdout, core_hz)
    assert cycles, result.stdout
    for name, value in cycles.items():
        assert value > 0, f"{name}: {value} cycles"

    with report.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("function", "cycles"))
        for name, value in cycles.items():
            writer.writerow((name, f"{value:.2f}"))
