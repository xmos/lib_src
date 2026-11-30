# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Render XS3 compiler memory reports into the user-guide RST tables.

Usage:
    python doc/python/generate_memory_usage.py <report.csv> doc/rst
"""

import argparse
import csv
from pathlib import Path


FIELDS = ("profile", "stack", "code", "data")
PROFILES = (
    ("asrc_scalar", "HiFi ASRC (scalar)"),
    ("asrc_vpu", "HiFi ASRC (VPU)"),
    ("ssrc_scalar", "HiFi SSRC (scalar)"),
    ("ssrc_vpu", "HiFi SSRC (VPU)"),
    ("fixed_ds3", "Fixed-factor-of-3 downsampler"),
    ("fixed_os3", "Fixed-factor-of-3 upsampler"),
    ("fixed_voice", "Fixed-factor voice API (scalar)"),
    ("fixed_vpu_poly", "Fixed-factor VPU polyphase API"),
    ("async_fifo", "Asynchronous FIFO and timestamp interpolation"),
    ("asrc_task", "ASRC task API (includes ASRC)"),
)
GROUPS = (
    ("multi_rate_hifi_src.rst", "SSRC", ("ssrc_scalar", "ssrc_vpu")),
    ("multi_rate_hifi_src.rst", "ASRC", ("asrc_scalar", "asrc_vpu")),
    ("fixed_ratio_src.rst", "FIXED HIFI", ("fixed_ds3", "fixed_os3")),
    ("fixed_ratio_src.rst", "FIXED VOICE", ("fixed_voice",)),
    ("fixed_ratio_src.rst", "FIXED VPU", ("fixed_vpu_poly",)),
    ("asynchronous_fifo/asynchronous_fifo.rst", "FIFO", ("async_fifo",)),
    ("asrc_task/asrc_task.rst", "ASRC TASK", ("asrc_task",)),
)
EXPECTED_PROFILES = {
    *(f"baseline_{profile}" for profile, _ in PROFILES),
    *(profile for profile, _ in PROFILES),
}


def read_reports(path):
    reports = {}
    with path.open(newline="", encoding="utf-8") as report:
        reader = csv.DictReader(report)
        if reader.fieldnames != list(FIELDS):
            raise ValueError(
                f"{path}: expected columns {list(FIELDS)}, "
                f"got {reader.fieldnames}"
            )
        for row in reader:
            profile = row["profile"]
            if profile not in EXPECTED_PROFILES:
                raise ValueError(
                    f"{path}:{reader.line_num}: unexpected profile {profile!r}"
                )
            if profile in reports:
                raise ValueError(
                    f"{path}:{reader.line_num}: duplicate profile {profile!r}"
                )
            try:
                values = {key: int(row[key]) for key in FIELDS[1:]}
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"{path}:{reader.line_num}: invalid memory value"
                ) from error
            if any(value < 0 for value in values.values()):
                raise ValueError(
                    f"{path}:{reader.line_num}: memory values must be "
                    "non-negative"
                )
            reports[profile] = values

    missing = EXPECTED_PROFILES - reports.keys()
    if missing:
        raise ValueError(
            f"{path}: missing {len(missing)} profiles, e.g. {min(missing)}"
        )
    return reports


def render_table(reports, profiles):
    lines = [
        ".. list-table:: Incremental XS3 memory usage by API profile (bytes)",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 40 15 15 15 15",
        "",
        "   * - API profile",
        "     - Code",
        "     - Stack",
        "     - Library data",
        "     - Total",
    ]
    labels = dict(PROFILES)
    for profile in profiles:
        label = labels[profile]
        baseline = f"baseline_{profile}"
        deltas = {
            key: reports[profile][key] - reports[baseline][key]
            for key in FIELDS[1:]
        }
        if any(value < 0 for value in deltas.values()):
            raise ValueError(
                f"{profile}: memory usage is below its {baseline} baseline"
            )
        lines.extend(
            (
                f"   * - {label}",
                f"     - {deltas['code']}",
                f"     - {deltas['stack']}",
                f"     - {deltas['data']}",
                f"     - {sum(deltas.values())}",
            )
        )
    return "\n".join(lines)


def update_document(path, document, reports, group, profiles):
    begin = f".. BEGIN GENERATED MEMORY {group}"
    end = f".. END GENERATED MEMORY {group}"
    if (
        document.count(begin) != 1
        or document.count(end) != 1
        or document.index(begin) > document.index(end)
    ):
        raise ValueError(
            f"{path}: expected one ordered pair of {group} table markers"
        )
    before, rest = document.split(begin)
    _, after = rest.split(end)
    return (
        f"{before}{begin}\n\n{render_table(reports, profiles)}\n\n{end}{after}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "report", type=Path, help="CSV written by the XS3 test"
    )
    parser.add_argument(
        "output", type=Path, help="directory containing the RST pages"
    )
    args = parser.parse_args()

    try:
        reports = read_reports(args.report)
        documents = {}
        for name, group, profiles in GROUPS:
            path = args.output / name
            if path not in documents:
                documents[path] = path.read_text(encoding="utf-8")
            documents[path] = update_document(
                path, documents[path], reports, group, profiles
            )
        for path, document in documents.items():
            path.write_text(document, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
