# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Update the generated tables in the resource usage RST files.

Jenkins runs this script using the four XS3 and VX4 ASRC and SSRC reports and
the two xcore-200 and XS3 voice SRC reports collected in tests/sim_tests. To
run it manually, use:
    python doc/python/generate_mips_usage.py <report-directory> doc/rst
"""

import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path


RATES = (44100, 48000, 88200, 96000, 176400, 192000)
DEVIATIONS = ("0.990099", "1.000000", "1.009999")
PROFILES = ("scalar", "vpu")
BEGIN = ".. BEGIN GENERATED TABLES"
END = ".. END GENERATED TABLES"
TABLES = (
    ("xs3a", "scalar",
     "Scalar (xcore-200, XS3 and VX4 without VPU; XS3 measurements)"),
    ("xs3a", "vpu", "XS3 VPU"),
    ("vx4b", "vpu", "VX4 VPU"),
)
VOICE_DOCUMENT = "fixed_ratio_src.rst"
# Each voice function is called once or twice per 16 kHz sample.
VOICE_CALL_RATE = 16000
SCALAR_VOICE = (
    ("src_ds3_voice_add_sample", 2),
    ("src_ds3_voice_add_final_sample", 1),
    ("src_us3_voice_input_sample", 1),
    ("src_us3_voice_get_next_sample", 2),
)
SCALAR_VOICE_CONVERSIONS = (
    ("48 kHz to 16 kHz (``src_ds3_voice``)",
     ("src_ds3_voice_add_sample", "src_ds3_voice_add_final_sample")),
    ("16 kHz to 48 kHz (``src_us3_voice``)",
     ("src_us3_voice_input_sample", "src_us3_voice_get_next_sample")),
)
VPU_VOICE = (
    ("src_ff3_96t_ds", "48 kHz to 16 kHz"),
    ("src_ff3_96t_us", "16 kHz to 48 kHz"),
    ("src_rat_2_3_96t_ds", "48 kHz to 32 kHz"),
    ("src_rat_3_2_96t_us", "32 kHz to 48 kHz"),
)
VOICE_FUNCTIONS = {
    "xs2a": tuple(name for name, _ in SCALAR_VOICE),
    "xs3a": tuple(name for name, _ in SCALAR_VOICE + VPU_VOICE),
}


def read_report(path, src_type):
    """Read and validate the matrix for one converter and architecture."""
    header = ["input_sr", "output_sr"]
    if src_type == "asrc":
        header.append("fs_deviation")
    header += ["profile", "MIPS"]

    deviations = DEVIATIONS if src_type == "asrc" else ("",)
    expected = {
        (input_rate, output_rate, deviation, profile)
        for input_rate in RATES
        for output_rate in RATES
        for deviation in deviations
        for profile in PROFILES
    }
    results = {}
    with path.open(newline="", encoding="utf-8") as report:
        reader = csv.DictReader(report)
        if reader.fieldnames != header:
            raise ValueError(
                f"{path}: expected columns {header}, got {reader.fieldnames}"
            )
        for row in reader:
            try:
                key = (
                    int(row["input_sr"]),
                    int(row["output_sr"]),
                    row["fs_deviation"] if src_type == "asrc" else "",
                    row["profile"],
                )
                value = Decimal(row["MIPS"])
            except (TypeError, ValueError, InvalidOperation) as error:
                raise ValueError(
                    f"{path}:{reader.line_num}: invalid report row"
                ) from error
            if key not in expected:
                raise ValueError(
                    f"{path}:{reader.line_num}: unexpected configuration {key}"
                )
            if key in results:
                raise ValueError(
                    f"{path}:{reader.line_num}: duplicate configuration {key}"
                )
            if not value.is_finite() or value <= 0:
                raise ValueError(
                    f"{path}:{reader.line_num}: invalid MIPS value {value}"
                )
            results[key] = value

    missing = expected - results.keys()
    if missing:
        raise ValueError(
            f"{path}: missing {len(missing)} configurations, "
            f"e.g. {min(missing)}"
        )
    return results


def read_voice_report(path, functions):
    """Read and validate the cycles per call for one architecture."""
    header = ["function", "cycles"]
    results = {}
    with path.open(newline="", encoding="utf-8") as report:
        reader = csv.DictReader(report)
        if reader.fieldnames != header:
            raise ValueError(
                f"{path}: expected columns {header}, got {reader.fieldnames}"
            )
        for row in reader:
            name = row["function"]
            try:
                value = Decimal(row["cycles"])
            except (TypeError, InvalidOperation) as error:
                raise ValueError(
                    f"{path}:{reader.line_num}: invalid report row"
                ) from error
            if name not in functions:
                raise ValueError(
                    f"{path}:{reader.line_num}: unexpected function {name!r}"
                )
            if name in results:
                raise ValueError(
                    f"{path}:{reader.line_num}: duplicate function {name!r}"
                )
            if not value.is_finite() or value <= 0:
                raise ValueError(
                    f"{path}:{reader.line_num}: invalid cycles value {value}"
                )
            results[name] = value

    missing = set(functions) - results.keys()
    if missing:
        raise ValueError(
            f"{path}: missing {len(missing)} functions, e.g. {min(missing)}"
        )
    return results


def voice_mhz(cycles):
    """Return MHz per channel for cycles spent per 16 kHz sample."""
    mhz = cycles * VOICE_CALL_RATE / Decimal(1000000)
    return mhz.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def whole_cycles(cycles):
    """Return cycles rounded to the nearest whole cycle for display."""
    return cycles.to_integral_value(rounding=ROUND_HALF_UP)


def render_scalar_voice(reports):
    calls = dict(SCALAR_VOICE)
    lines = [
        ".. _fig_ff3v_mhz:",
        "",
        ".. list-table:: Voice SRC usage per channel (MHz): "
        "Scalar (xcore-200 and XS3)",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 46 27 27",
        "",
        "   * - Conversion",
        "     - xcore-200",
        "     - XS3",
    ]
    for conversion, names in SCALAR_VOICE_CONVERSIONS:
        lines.append(f"   * - {conversion}")
        for architecture in ("xs2a", "xs3a"):
            cycles = sum(
                calls[name] * reports[architecture][name] for name in names
            )
            lines.append(f"     - {voice_mhz(cycles)}")
    lines.extend((
        "",
        ".. list-table:: Voice SRC thread cycles per call: "
        "Scalar (xcore-200 and XS3)",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 46 18 18 18",
        "",
        "   * - Function",
        "     - Calls per 16 kHz sample",
        "     - xcore-200",
        "     - XS3",
    ))
    for name, count in SCALAR_VOICE:
        lines.extend((f"   * - ``{name}``", f"     - {count}"))
        lines.extend(
            f"     - {whole_cycles(reports[architecture][name])}"
            for architecture in ("xs2a", "xs3a")
        )
    return "\n".join(lines)


def render_vpu_voice(reports):
    lines = [
        ".. _fig_ff3_vpu_mhz:",
        "",
        ".. list-table:: Voice SRC usage per channel (MHz): XS3 VPU",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 34 30 18 18",
        "",
        "   * - Function",
        "     - Conversion",
        "     - Thread cycles per call",
        "     - MHz",
    ]
    for name, conversion in VPU_VOICE:
        cycles = reports["xs3a"][name]
        lines.extend((
            f"   * - ``{name}``",
            f"     - {conversion}",
            f"     - {whole_cycles(cycles)}",
            f"     - {voice_mhz(cycles)}",
        ))
    return "\n".join(lines)


def replace_between(path, document, begin, end, label, content):
    if (document.count(begin) != 1 or document.count(end) != 1
            or document.index(begin) > document.index(end)):
        raise ValueError(
            f"{path}: expected one ordered pair of {label} markers"
        )
    before, rest = document.split(begin)
    _, after = rest.split(end)
    return f"{before}{begin}\n\n{content}\n\n{end}{after}"


def update_voice_document(path, reports):
    document = path.read_text(encoding="utf-8")
    for group, render in (
        ("FIXED VOICE", render_scalar_voice),
        ("FIXED VPU", render_vpu_voice),
    ):
        document = replace_between(
            path, document,
            f".. BEGIN GENERATED MIPS {group}",
            f".. END GENERATED MIPS {group}",
            f"{group} MIPS table", render(reports),
        )
    return document


def render_table(src_type, architecture, profile, title, results, index):
    label = (f"fig_{src_type}_mhz" if index == 0
             else f"fig_{src_type}_{architecture}_vpu_mhz")
    lines = [
        f".. _{label}:",
        "",
        f".. list-table:: {src_type.upper()} usage per channel (MHz): {title}",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 22 13 13 13 13 13 13",
        "",
        "   * - Input / output rate",
    ]
    lines.extend(f"     - {rate / 1000:g} kHz" for rate in RATES)
    deviations = DEVIATIONS if src_type == "asrc" else ("",)
    for input_rate in RATES:
        lines.append(f"   * - {input_rate / 1000:g} kHz")
        for output_rate in RATES:
            peak = max(
                results[input_rate, output_rate, deviation, profile]
                for deviation in deviations
            )
            rounded = peak.to_integral_value(rounding=ROUND_CEILING)
            lines.append(f"     - {rounded}")
    return "\n".join(lines)


def update_document(path, src_type, reports):
    document = path.read_text(encoding="utf-8")
    tables = [
        render_table(
            src_type, architecture, profile, title, reports[architecture],
            index,
        )
        for index, (architecture, profile, title) in enumerate(TABLES)
    ]
    return replace_between(
        path, document, BEGIN, END, "table", "\n\n".join(tables)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "reports", type=Path, help="directory containing the six MIPS reports"
    )
    parser.add_argument(
        "output", type=Path, help="directory containing resource usage RST"
    )
    parser.add_argument(
        "--source",
        help="accepted for compatibility; no longer included in the output",
    )
    args = parser.parse_args()

    try:
        documents = {}
        for src_type in ("asrc", "ssrc"):
            reports = {
                architecture: read_report(
                    args.reports
                    / f"mips_report_{src_type}_{architecture}.csv",
                    src_type,
                )
                for architecture in ("xs3a", "vx4b")
            }
            output = args.output / f"resource_usage_mips_{src_type}.rst"
            documents[output] = update_document(output, src_type, reports)
        voice_reports = {
            architecture: read_voice_report(
                args.reports / f"mips_report_voice_{architecture}.csv",
                functions,
            )
            for architecture, functions in VOICE_FUNCTIONS.items()
        }
        output = args.output / VOICE_DOCUMENT
        documents[output] = update_voice_document(output, voice_reports)
        for output, document in documents.items():
            output.write_text(document, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
