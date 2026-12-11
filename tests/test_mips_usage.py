# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

import csv
import subprocess
import sys
from pathlib import Path

import pytest

from sim_tests import test_mrhf


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "doc/python/generate_mips_usage.py"
)
RATES = (44100, 48000, 88200, 96000, 176400, 192000)
DEVIATIONS = ("0.990099", "1.000000", "1.009999")
SCALAR_VOICE = (
    "src_ds3_voice_add_sample",
    "src_ds3_voice_add_final_sample",
    "src_us3_voice_input_sample",
    "src_us3_voice_get_next_sample",
)
VOICE_FUNCTIONS = {
    "xs2a": SCALAR_VOICE,
    "xs3a": SCALAR_VOICE + (
        "src_ff3_96t_ds",
        "src_ff3_96t_us",
        "src_rat_2_3_96t_ds",
        "src_rat_3_2_96t_us",
    ),
}
DOCUMENTS = (
    "resource_usage_mips_asrc.rst",
    "resource_usage_mips_ssrc.rst",
    "fixed_ratio_src.rst",
)


@pytest.mark.parametrize("src_type,architecture,report_exists", [
    ("ssrc", "xs3a", True),
    ("asrc", "vx4b", True),
    ("asrc", "xs3a", False),
])
def test_prepare_removes_only_its_mips_report(
    tmp_path, monkeypatch, src_type, architecture, report_exists
):
    # Isolate report files and temporarily select the architecture.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(f"{src_type.upper()}_TEST_PROFILE", architecture)
    target = Path(f"mips_report_{src_type}_{architecture}.csv")
    other = Path("mips_report_ssrc_vx4b.csv")
    other.touch()
    if report_exists:
        target.touch()

    # Skip builds and golden generation while checking cleanup happens first.
    def check_cleanup(*_args):
        assert not target.exists()

    for name in ("build_host_app_xcommon_cmake", "build_firmware_xcommon_cmake", "gen_golden"):
        monkeypatch.setattr(test_mrhf, name, check_cleanup)

    test_mrhf.test_prepare(src_type)
    assert not target.exists()
    assert other.exists()


def write_reports(directory):
    for src_type in ("asrc", "ssrc"):
        for architecture in ("xs3a", "vx4b"):
            path = directory / f"mips_report_{src_type}_{architecture}.csv"
            with path.open("w", newline="", encoding="utf-8") as report:
                writer = csv.writer(report)
                header = ["input_sr", "output_sr"]
                if src_type == "asrc":
                    header.append("fs_deviation")
                writer.writerow(header + ["profile", "MIPS"])
                for input_index, input_rate in enumerate(RATES):
                    for output_index, output_rate in enumerate(RATES):
                        for profile in ("scalar", "vpu"):
                            base = (10 if profile == "scalar" else 20)
                            if architecture == "vx4b":
                                base += 10
                            base += input_index * 7 + output_index
                            deviations = (
                                DEVIATIONS if src_type == "asrc" else ("",)
                            )
                            for deviation_index, deviation in enumerate(
                                deviations
                            ):
                                row = [input_rate, output_rate]
                                if src_type == "asrc":
                                    row.append(deviation)
                                offset = ("0.1", "0.2", "1.3")[deviation_index]
                                value = base + float(offset)
                                writer.writerow(row + [profile, value])
    for architecture, functions in VOICE_FUNCTIONS.items():
        path = directory / f"mips_report_voice_{architecture}.csv"
        with path.open("w", newline="", encoding="utf-8") as report:
            writer = csv.writer(report)
            writer.writerow(["function", "cycles"])
            base = 100 if architecture == "xs2a" else 200
            for index, name in enumerate(functions):
                offset = ("0.4", "0.5")[index % 2]
                writer.writerow([name, base + index * 10 + float(offset)])


def generated(document, group):
    return document.split(f".. BEGIN GENERATED MIPS {group}")[1].split(
        f".. END GENERATED MIPS {group}"
    )[0]


def run_generator(reports, output, source=None):
    command = [sys.executable, str(SCRIPT), str(reports), str(output)]
    if source is not None:
        command.extend(["--source", source])
    return subprocess.run(
        command,
        capture_output=True, text=True,
    )


def copy_documents(directory):
    for name in DOCUMENTS:
        source = SCRIPT.parents[1] / "rst" / name
        (directory / name).write_text(source.read_text())


def test_generates_tables_from_correct_reports_and_deviation_maximum(tmp_path):
    write_reports(tmp_path)
    copy_documents(tmp_path)
    path = tmp_path / "resource_usage_mips_asrc.rst"
    text = path.read_text().replace(
        "The ASRC uses cascaded",
        "A custom introduction. The ASRC uses cascaded",
    )
    path.write_text(text + "\nA custom conclusion.\n")
    result = run_generator(tmp_path, tmp_path, source="test reports")
    assert result.returncode == 0, result.stderr

    asrc = path.read_text()
    ssrc = (tmp_path / "resource_usage_mips_ssrc.rst").read_text()
    for document in (asrc, ssrc):
        assert document.count(".. list-table::") == 3
        for table in document.split(".. list-table::")[1:]:
            assert "   :width: 100%\n" in table
            assert "   :widths: 22 13 13 13 13 13 13\n" in table
        assert "two-channel instance" in document.replace("\n", " ")
        assert "XS3 measurements" in document
        assert "Report source:" not in document

    assert asrc.startswith("A custom introduction.")
    assert asrc.endswith("\nA custom conclusion.\n")
    assert "archived simulator reports" not in asrc
    scalar, xs3_vpu, vx4_vpu = asrc.split(".. list-table::")[1:]
    assert "   * - 44.1 kHz\n     - 12\n     - 13" in scalar
    assert "   * - 48 kHz\n     - 19\n     - 20" in scalar
    assert "   * - 44.1 kHz\n     - 22\n     - 23" in xs3_vpu
    assert "   * - 44.1 kHz\n     - 32\n     - 33" in vx4_vpu
    assert "0.990099, 1.000000 and 1.009999" in asrc
    assert "first channel" in asrc

    voice = (tmp_path / "fixed_ratio_src.rst").read_text()
    scalar = generated(voice, "FIXED VOICE")
    label, scalar_mhz, scalar_cycles = scalar.split(".. list-table::")
    assert ".. _fig_ff3v_mhz:" in label
    assert scalar_mhz.startswith(
        " Voice SRC usage per channel (MHz): Scalar (xcore-200 and XS3)\n"
    )
    assert scalar_cycles.startswith(
        " Voice SRC thread cycles per call: Scalar (xcore-200 and XS3)\n"
    )
    assert (
        "   * - ``src_ds3_voice_add_sample``\n"
        "     - 2\n     - 100\n     - 200\n"
    ) in scalar_cycles
    assert (
        "   * - ``src_ds3_voice_add_final_sample``\n"
        "     - 1\n     - 111\n     - 211\n"
    ) in scalar_cycles
    assert (
        "   * - 48 kHz to 16 kHz (``src_ds3_voice``)\n"
        "     - 4.98\n     - 9.78\n"
    ) in scalar_mhz
    assert (
        "   * - 16 kHz to 48 kHz (``src_us3_voice``)\n"
        "     - 6.12\n     - 10.92\n"
    ) in scalar_mhz
    vpu = generated(voice, "FIXED VPU")
    assert vpu.count(".. list-table::") == 1
    assert (
        ".. _fig_ff3_vpu_mhz:\n\n"
        ".. list-table:: Voice SRC usage per channel (MHz): XS3 VPU\n"
    ) in vpu
    assert "     - MHz\n" in vpu
    assert "MIPS" not in scalar + vpu
    assert (
        "   * - ``src_ff3_96t_ds``\n     - 48 kHz to 16 kHz\n"
        "     - 240\n     - 3.84\n"
    ) in vpu
    assert (
        "   * - ``src_rat_3_2_96t_us``\n     - 32 kHz to 48 kHz\n"
        "     - 271\n     - 4.34\n"
    ) in vpu
    assert "src_ds3_voice" not in vpu
    assert ".. BEGIN GENERATED MEMORY FIXED VPU" in voice

    result = run_generator(tmp_path, tmp_path)
    assert result.returncode == 0, result.stderr
    assert path.read_text() == asrc
    assert (tmp_path / "fixed_ratio_src.rst").read_text() == voice


@pytest.mark.parametrize("name, corruption, message", [
    ("mips_report_asrc_xs3a.csv", "missing", "missing 1 configurations"),
    ("mips_report_asrc_xs3a.csv", "duplicate", "duplicate configuration"),
    ("mips_report_asrc_xs3a.csv", "nonfinite", "invalid MIPS value"),
    ("mips_report_voice_xs3a.csv", "missing", "missing 1 functions"),
    ("mips_report_voice_xs2a.csv", "duplicate", "duplicate function"),
    ("mips_report_voice_xs3a.csv", "nonfinite", "invalid cycles value"),
])
def test_rejects_incomplete_or_invalid_reports(
    tmp_path, name, corruption, message
):
    write_reports(tmp_path)
    copy_documents(tmp_path)
    originals = {
        document: (tmp_path / document).read_text() for document in DOCUMENTS
    }
    report = tmp_path / name
    lines = report.read_text().splitlines()
    if corruption == "missing":
        lines.pop()
    elif corruption == "duplicate":
        lines.append(lines[-1])
    else:
        lines[-1] = lines[-1].rsplit(",", 1)[0] + ",NaN"
    report.write_text("\n".join(lines) + "\n")

    result = run_generator(tmp_path, tmp_path)
    assert result.returncode != 0
    assert message in result.stderr
    for document, original in originals.items():
        assert (tmp_path / document).read_text() == original


@pytest.mark.parametrize("markers", [
    ".. BEGIN GENERATED TABLES\n",
    ".. END GENERATED TABLES\n.. BEGIN GENERATED TABLES\n",
    ".. BEGIN GENERATED TABLES\n.. BEGIN GENERATED TABLES\n"
    ".. END GENERATED TABLES\n",
])
def test_rejects_invalid_table_markers_without_modifying_documents(
    tmp_path, markers
):
    write_reports(tmp_path)
    copy_documents(tmp_path)
    ssrc = tmp_path / "resource_usage_mips_ssrc.rst"
    asrc = tmp_path / "resource_usage_mips_asrc.rst"
    original_asrc = asrc.read_text()
    ssrc.write_text(markers)

    result = run_generator(tmp_path, tmp_path)
    assert result.returncode != 0
    assert "expected one ordered pair of table markers" in result.stderr
    assert asrc.read_text() == original_asrc
    assert ssrc.read_text() == markers


def test_rejects_missing_voice_markers_without_modifying_documents(tmp_path):
    write_reports(tmp_path)
    copy_documents(tmp_path)
    voice = tmp_path / "fixed_ratio_src.rst"
    text = voice.read_text().replace(".. END GENERATED MIPS FIXED VPU", "")
    voice.write_text(text)
    originals = {
        document: (tmp_path / document).read_text() for document in DOCUMENTS
    }

    result = run_generator(tmp_path, tmp_path)
    assert result.returncode != 0
    assert "FIXED VPU MIPS table markers" in result.stderr
    for document, original in originals.items():
        assert (tmp_path / document).read_text() == original
