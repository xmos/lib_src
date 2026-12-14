# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

import re
import subprocess
from pathlib import Path

from utils import usage_tables

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "tests/firmware/test_memory_usage"
PROFILES = tuple(
    name
    for profile, _ in usage_tables.MEMORY_PROFILES
    for name in (profile, f"baseline_{profile}")
)

LINK_RE = re.compile(
    r"Linking C executable [^\r\n]*"
    r"test_memory_usage_(?P<profile>[a-z0-9_]+)\.xe"
)
REPORT_RE = re.compile(
    r"Constraint check for tile\[0\]:\s*"
    r"Memory available:\s*(?P<available>\d+),\s*"
    r"used:\s*(?P<used>\d+).*?"
    r"\(Stack:\s*(?P<stack>\d+),\s*"
    r"Code:\s*(?P<code>\d+),\s*"
    r"Data:\s*(?P<data>\d+)\)",
    re.DOTALL,
)


def parse_xcc_reports(output):
    """Return each target's tile-zero xcc memory report."""
    links = list(LINK_RE.finditer(output))
    reports = {}
    for index, link in enumerate(links):
        profile = link.group("profile")
        if profile in reports:
            raise ValueError(f"duplicate xcc report for {profile}")
        end = (
            links[index + 1].start()
            if index + 1 < len(links)
            else len(output)
        )
        match = REPORT_RE.search(output, link.end(), end)
        if match is None:
            raise ValueError(f"missing tile[0] xcc report for {profile}")
        report = {
            key: int(match.group(key))
            for key in ("available", "used", "stack", "code", "data")
        }
        if report["used"] != report["stack"] + report["code"] + report["data"]:
            raise ValueError(f"inconsistent xcc memory totals for {profile}")
        reports[profile] = report

    missing = set(PROFILES) - reports.keys()
    extra = reports.keys() - set(PROFILES)
    if missing or extra:
        raise ValueError(
            f"unexpected xcc report profiles; missing={sorted(missing)}, "
            f"extra={sorted(extra)}"
        )
    return reports


def test_xs3_memory_profiles(tmp_path, pytestconfig):
    """Build API profiles with xcc -report and check them with the reference.

    With --update, rewrite the reference JSON and memory tables instead.
    """
    version = subprocess.run(
        ["xcc", "--version"], capture_output=True, text=True, check=False
    )
    assert version.returncode == 0, version.stderr
    assert "XTC version: 15.3.1" in version.stdout, version.stdout

    build_dir = tmp_path / "test_memory_usage_build"
    configure = subprocess.run(
        [
            "cmake",
            "-G",
            "Unix Makefiles",
            "-S",
            str(FIRMWARE),
            "-B",
            str(build_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert configure.returncode == 0, configure.stdout + configure.stderr

    build = subprocess.run(
        ["xmake", "-C", str(build_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert build.returncode == 0, build.stdout + build.stderr
    reports = parse_xcc_reports(build.stdout)

    for profile in PROFILES:
        if profile.startswith("baseline_"):
            continue
        symbols = {}
        for variant in (profile, f"baseline_{profile}"):
            binary = (
                FIRMWARE / "bin" / variant / f"test_memory_usage_{variant}.xe"
            )
            result = subprocess.run(
                ["xobjdump", "-t", str(binary)],
                capture_output=True,
                text=True,
                check=True,
            )
            symbols[variant] = result.stdout
        sizes = []
        for variant, output in symbols.items():
            storage = re.search(
                r"^0x[0-9a-f]+ l O \S+\s+0x([0-9a-f]+) app$",
                output,
                re.MULTILINE,
            )
            assert storage, f"application storage missing from {variant}"
            sizes.append(int(storage.group(1), 16))
        assert sizes[0] == sizes[1], profile
        baseline = symbols[f"baseline_{profile}"]
        stack = re.search(
            r"^0x([0-9a-f]+) g\s+\*ABS\*\s+0x[0-9a-f]+ main\.nstackwords$",
            baseline,
            re.MULTILINE,
        )
        assert stack and int(stack.group(1), 16) >= 128, profile
        if profile == "async_fifo":
            assert re.search(
                r"\.text\s+0x[0-9a-f]+ asrc_timestamp_interpolation$",
                symbols[profile], re.MULTILINE,
            )
            assert not re.search(
                r"\.text\s+0x[0-9a-f]+ asrc_init$",
                symbols[profile], re.MULTILINE,
            )

    measured = {
        profile: {
            field: reports[profile][field]
            for field in usage_tables.MEMORY_FIELDS
        }
        for profile in PROFILES
    }
    directories = [usage_tables.MEMORY_DIR / usage_tables.MEASURED]
    update = pytestconfig.getoption("--update", default=False)
    if update:
        directories.append(usage_tables.MEMORY_DIR)
    for directory in directories:
        errors = usage_tables.write_reference(
            directory, usage_tables.MEMORY_REFERENCE.name, measured,
            usage_tables.MEMORY_RENDERERS,
        )
        assert not errors, "\n".join(errors)
    if update:
        return

    reference = usage_tables.load_reference(usage_tables.MEMORY_REFERENCE)
    errors = [
        usage_tables.check_value(
            f"{profile} {field}", value, reference, (profile, field),
            usage_tables.MEMORY_TOLERANCE, Path(__file__).name,
        )
        for profile, fields in measured.items()
        for field, value in fields.items()
    ]
    errors = [error for error in errors if error]
    assert not errors, "\n".join(errors)
