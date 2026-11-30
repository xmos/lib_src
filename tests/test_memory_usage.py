# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "tests/firmware/test_memory_usage"
REPORT_PATH = ROOT / "tests/sim_tests/memory_usage.csv"
GENERATOR = ROOT / "doc/python/generate_memory_usage.py"
PROFILES = (
    "asrc_scalar",
    "asrc_task",
    "asrc_vpu",
    "async_fifo",
    "baseline_asrc_scalar",
    "baseline_asrc_task",
    "baseline_asrc_vpu",
    "baseline_async_fifo",
    "baseline_fixed_ds3",
    "baseline_fixed_os3",
    "baseline_fixed_voice",
    "baseline_fixed_vpu_poly",
    "baseline_ssrc_scalar",
    "baseline_ssrc_vpu",
    "fixed_ds3",
    "fixed_os3",
    "fixed_voice",
    "fixed_vpu_poly",
    "ssrc_scalar",
    "ssrc_vpu",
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


def test_xs3_memory_profiles(tmp_path, record_property):
    """Build API profiles with xcc -report and save the raw byte totals."""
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

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as report:
        writer = csv.DictWriter(
            report, fieldnames=("profile", "stack", "code", "data")
        )
        writer.writeheader()
        for profile in PROFILES:
            writer.writerow(
                {
                    "profile": profile,
                    "stack": reports[profile]["stack"],
                    "code": reports[profile]["code"],
                    "data": reports[profile]["data"],
                }
            )
    record_property("memory_usage_report", str(REPORT_PATH))


DOCUMENT_GROUPS = {
    "multi_rate_hifi_src.rst": ("SSRC", "ASRC"),
    "fixed_ratio_src.rst": ("FIXED HIFI", "FIXED VOICE", "FIXED VPU"),
    "asynchronous_fifo/asynchronous_fifo.rst": ("FIFO",),
    "asrc_task/asrc_task.rst": ("ASRC TASK",),
}


def create_documents(docs):
    for name, groups in DOCUMENT_GROUPS.items():
        path = docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "Intro text.\n\n"
            + "".join(
                f".. BEGIN GENERATED MEMORY {group}\n"
                f".. END GENERATED MEMORY {group}\n\n"
                for group in groups
            )
            + "Conclusion text.\n",
            encoding="utf-8",
        )


def test_generator_writes_tables_in_matching_sections(tmp_path):
    report = tmp_path / "memory_usage.csv"
    rows = [
        (profile, 100, 200, 300)
        for profile in PROFILES if profile.startswith("baseline_")
    ]
    rows.extend(
        (profile, 200 + i, 400 + i, 600 + i)
        for i, profile in enumerate(PROFILES)
        if not profile.startswith("baseline_")
    )
    with report.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("profile", "stack", "code", "data"))
        writer.writerows(rows)

    docs = tmp_path / "docs"
    docs.mkdir()
    create_documents(docs)
    result = subprocess.run(
        [sys.executable, str(GENERATOR), str(report), str(docs)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    generated = {
        name: (docs / name).read_text(encoding="utf-8")
        for name in DOCUMENT_GROUPS
    }
    for text in generated.values():
        assert text.startswith("Intro text.\n")
        assert text.endswith("Conclusion text.\n")
    multi = generated["multi_rate_hifi_src.rst"]
    ssrc = multi.split(".. BEGIN GENERATED MEMORY SSRC")[1].split(
        ".. END GENERATED MEMORY SSRC"
    )[0]
    asrc = multi.split(".. BEGIN GENERATED MEMORY ASRC")[1].split(
        ".. END GENERATED MEMORY ASRC"
    )[0]
    assert (
        "   * - HiFi ASRC (scalar)\n"
        "     - 200\n"
        "     - 100\n"
        "     - 300\n"
        "     - 600\n"
    ) in asrc
    assert "HiFi ASRC (VPU)" in asrc
    assert "HiFi SSRC" not in asrc
    assert "HiFi SSRC (scalar)" in ssrc and "HiFi SSRC (VPU)" in ssrc
    assert "HiFi ASRC" not in ssrc
    fixed = generated["fixed_ratio_src.rst"]
    for group, labels in (
        ("FIXED HIFI", ("Fixed-factor-of-3 downsampler",
                        "Fixed-factor-of-3 upsampler")),
        ("FIXED VOICE", ("Fixed-factor voice API (scalar)",)),
        ("FIXED VPU", ("Fixed-factor VPU polyphase API",)),
    ):
        table = fixed.split(f".. BEGIN GENERATED MEMORY {group}")[1].split(
            f".. END GENERATED MEMORY {group}"
        )[0]
        for label in labels:
            assert label in table
    assert "Asynchronous FIFO and timestamp interpolation" in generated[
        "asynchronous_fifo/asynchronous_fifo.rst"
    ]
    assert "ASRC task API (includes ASRC)" in generated[
        "asrc_task/asrc_task.rst"
    ]
    result = subprocess.run(
        [sys.executable, str(GENERATOR), str(report), str(docs)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    for name, text in generated.items():
        assert (docs / name).read_text(encoding="utf-8") == text


def test_generator_rejects_incomplete_report_without_changing_rst(tmp_path):
    report = tmp_path / "memory_usage.csv"
    with report.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("profile", "stack", "code", "data"))
        writer.writerow(("baseline_asrc_scalar", 100, 200, 300))
    docs = tmp_path / "docs"
    docs.mkdir()
    create_documents(docs)
    originals = {
        name: (docs / name).read_text(encoding="utf-8")
        for name in DOCUMENT_GROUPS
    }

    result = subprocess.run(
        [sys.executable, str(GENERATOR), str(report), str(docs)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "missing" in result.stderr
    for name, original in originals.items():
        assert (docs / name).read_text(encoding="utf-8") == original


def test_generator_rejects_missing_marker_without_writing(tmp_path):
    report = tmp_path / "memory_usage.csv"
    with report.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("profile", "stack", "code", "data"))
        writer.writerows((profile, 100, 200, 300) for profile in PROFILES)
    docs = tmp_path / "docs"
    create_documents(docs)
    task = docs / "asrc_task/asrc_task.rst"
    task.write_text("Missing markers.\n", encoding="utf-8")
    originals = {
        name: (docs / name).read_text(encoding="utf-8")
        for name in DOCUMENT_GROUPS
    }

    result = subprocess.run(
        [sys.executable, str(GENERATOR), str(report), str(docs)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "ASRC TASK table markers" in result.stderr
    for name, original in originals.items():
        assert (docs / name).read_text(encoding="utf-8") == original


def test_resource_usage_check_compares_with_commit(tmp_path):
    scripts = tmp_path / "doc/python"
    scripts.mkdir(parents=True)
    checker = scripts / "check_resource_usage_matches.py"
    shutil.copy(ROOT / "doc/python/check_resource_usage_matches.py", checker)
    document = tmp_path / "doc/rst/multi_rate_hifi_src.rst"
    document.parent.mkdir(parents=True)
    document.write_text("Committed table\n", encoding="utf-8")
    unrelated = document.parent / "unrelated.rst"
    unrelated.write_text("Committed text\n", encoding="utf-8")

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "doc/rst"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=Test",
         "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
         "commit", "-qm",
         "Test baseline\n\nCo-authored-by: Copilot "
         "<223556219+Copilot@users.noreply.github.com>"],
        check=True,
    )
    command = [sys.executable, str(checker)]
    unrelated.write_text("Unrelated change\n", encoding="utf-8")
    assert subprocess.run(command, capture_output=True).returncode == 0

    document.write_text("Updated table\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", str(document)], check=True
    )
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 1
    assert "+Updated table" in result.stdout
    assert "committed" in result.stderr.lower()
    assert "MIPS CSV reports can be downloaded" in result.stderr
    assert "doc/python/README.txt" in result.stderr
    assert document.read_text(encoding="utf-8") == "Updated table\n"

    document.write_text(
        "".join(f"Updated row {i}\n" for i in range(40)), encoding="utf-8"
    )
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 1
    assert len(result.stdout.splitlines()) == 21
    assert result.stdout.splitlines()[-1].startswith("Diff truncated;")
