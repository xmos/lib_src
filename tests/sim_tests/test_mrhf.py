# Copyright 2016-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""
Test verify the operation of both SSRC and ASRC (which belong to the multi-rate HiFi SRC collection)
"""

import pytest
from utils.src_test_utils import gen_golden, run_dut, build_host_app_xcommon_cmake
from utils import ssrc_ref, usage_tables
from pathlib import Path
import os
import subprocess


NUM_SAMPLES_TO_PROCESS = 256
SR_LIST = (44100, 48000, 88200, 96000, 176400, 192000)
ASRC_DEVIATIONS = ("1.000000", "0.990099", "1.009999")
# SSRC tolerance in LSB against the reference (utils.ssrc_ref), by build and number of filter stages
# (0 to 3): the largest error measured on xsim, rounded up. Each stage truncates, and the VPU rounds
# each product.
SSRC_TOL = {"scalar": (0, 1.0, 2.1, 3.0), "vpu": (0, 7.8, 9.8, 11.8)}
# SSRC arithmetic noise limit in dBFS, by build: the highest measured on xsim, rounded up to a whole dB
SSRC_NOISE_LIMIT = {"scalar": -179, "vpu": -173}


def get_test_architecture(src_type):
    env_var = f"{src_type.upper()}_TEST_PROFILE"
    architecture = os.environ.get(env_var, "xs3a")
    if architecture not in ("xs3a", "vx4b"):
        pytest.fail(f"Unsupported {env_var}: {architecture}")
    return architecture


@pytest.mark.prepare
@pytest.mark.parametrize("src_type", [
    pytest.param("ssrc", marks=pytest.mark.skip(reason="SSRC is compared with utils.ssrc_ref")),
    "asrc",
])
def test_prepare(src_type):
    """ Builds the host reference and generates the golden reference signals on the host """
    get_test_architecture(src_type)
    host_app = build_host_app_xcommon_cmake(Path(__file__).parent / f"{src_type}_test")
    gen_golden(host_app, src_type, NUM_SAMPLES_TO_PROCESS, SR_LIST, SR_LIST, ASRC_DEVIATIONS if src_type == "asrc" else None)


@pytest.mark.main
@pytest.mark.parametrize("profile", ["scalar", "vpu"])
@pytest.mark.parametrize("sr_out", SR_LIST)
@pytest.mark.parametrize("sr_in", SR_LIST)
def test_ssrc(sr_in, sr_out, profile, request):
    """ Runs the signal through the simulator via an xcore test app and compares to the reference resampler """
    file_path = Path(__file__).parent
    xe = file_path / "ssrc_test" / "bin" / profile / f"ssrc_test_{profile}.xe"
    architecture = get_test_architecture("ssrc")
    tol = SSRC_TOL[profile][len(ssrc_ref.stages(sr_in, sr_out))]
    mips = run_dut(xe, sr_in, sr_out, "ssrc", NUM_SAMPLES_TO_PROCESS, profile=profile, ref_tol=tol,
                   noise_limit=SSRC_NOISE_LIMIT[profile])
    key = usage_tables.mrhf_key(sr_in, sr_out, None, profile)
    usage_tables.record_and_check(request, "ssrc", architecture, key, round(mips, 3), usage_tables.mrhf_tolerance(sr_in))


@pytest.mark.skip(reason="SSRC is compared with utils.ssrc_ref")
@pytest.mark.main
@pytest.mark.parametrize("profile,compare_mode", [("scalar", None), ("vpu", "abs_diff")])
@pytest.mark.parametrize("sr_out", SR_LIST)
@pytest.mark.parametrize("sr_in", SR_LIST)
def test_ssrc_c_model(sr_in, sr_out, profile, compare_mode):
    """ Runs the signal through the simulator via an xcore test app and compares to golden ref """
    xe = Path(__file__).parent / "ssrc_test" / "bin" / profile / f"ssrc_test_{profile}.xe"
    run_dut(xe, sr_in, sr_out, "ssrc", NUM_SAMPLES_TO_PROCESS, compare_mode=compare_mode, profile=profile)


@pytest.mark.main
@pytest.mark.parametrize("profile,compare_mode", [("scalar", None), ("vpu", "abs_diff")])
@pytest.mark.parametrize("sr_out", SR_LIST)
@pytest.mark.parametrize("sr_in", SR_LIST)
@pytest.mark.parametrize("fs_deviation", ASRC_DEVIATIONS)
def test_asrc(sr_in, sr_out, fs_deviation, profile, compare_mode, request):
    """ Runs the signal through the simulator via an xcore test app and compares to golden ref """
    file_path = Path(__file__).parent
    xe = file_path / "asrc_test" / "bin" / profile / f"asrc_test_{profile}.xe"
    architecture = get_test_architecture("asrc")
    mips = run_dut(xe, sr_in, sr_out, "asrc", NUM_SAMPLES_TO_PROCESS, fs_deviation=fs_deviation, compare_mode=compare_mode, profile=profile)
    key = usage_tables.mrhf_key(sr_in, sr_out, fs_deviation, profile)
    usage_tables.record_and_check(request, "asrc", architecture, key, round(mips, 3), usage_tables.mrhf_tolerance(sr_in))


@pytest.mark.main
@pytest.mark.parametrize("profile", ["scalar_8ch", "vpu_8ch"])
def test_ssrc_8ch(profile):
    """ Eight channels and a block size of 8 in a single SSRC instance at one rate pair, to check the inter-stage stack is large enough.
        Rate coverage is provided by the two channel test. """
    xe = Path(__file__).parent / "ssrc_test" / "bin" / profile / f"ssrc_test_{profile}.xe"
    build = profile.removesuffix("_8ch")
    run_dut(xe, 44100, 192000, "ssrc", NUM_SAMPLES_TO_PROCESS, profile=profile, num_channels=8,
            ref_tol=SSRC_TOL[build][len(ssrc_ref.stages(44100, 192000))], noise_limit=SSRC_NOISE_LIMIT[build])


@pytest.mark.skip(reason="SSRC is compared with utils.ssrc_ref")
@pytest.mark.main
@pytest.mark.parametrize("profile,compare_mode", [("scalar_8ch", None), ("vpu_8ch", "abs_diff")])
def test_ssrc_8ch_c_model(profile, compare_mode):
    """ As test_ssrc_8ch, compared to golden ref """
    xe = Path(__file__).parent / "ssrc_test" / "bin" / profile / f"ssrc_test_{profile}.xe"
    run_dut(xe, 44100, 192000, "ssrc", NUM_SAMPLES_TO_PROCESS, compare_mode=compare_mode, profile=profile, num_channels=8)


@pytest.mark.main
@pytest.mark.parametrize("profile,compare_mode", [("scalar_8ch", None), ("vpu_8ch", "abs_diff")])
def test_asrc_8ch(profile, compare_mode):
    """ Eight channels in a single ASRC instance at one rate pair, to check the inter-stage stack is large enough.
        Rate coverage is provided by the two channel test. """
    xe = Path(__file__).parent / "asrc_test" / "bin" / profile / f"asrc_test_{profile}.xe"
    run_dut(xe, 44100, 192000, "asrc", NUM_SAMPLES_TO_PROCESS, fs_deviation="0.990099", compare_mode=compare_mode, profile=profile, num_channels=8)


@pytest.mark.main
def test_asrc_profile_selftest():
    """Run the architecture-specific ASRC self-test firmware under xsim."""
    profile = os.environ.get("ASRC_TEST_PROFILE", "xs3a")
    firmware_names = {
        "xs3a": "asrc_vpu_test",
        "vx4b": "asrc_vpu_test",
    }
    firmware_name = firmware_names.get(profile)
    assert firmware_name is not None, f"Unsupported ASRC_TEST_PROFILE: {profile}"

    xe = Path(__file__).parent / firmware_name / "bin" / f"{firmware_name}.xe"
    result = subprocess.run(["xsim", str(xe)], capture_output=True, text=True, timeout=900)
    assert result.returncode == 0, (
        f"{profile} ASRC self-test exited {result.returncode} for {xe}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
