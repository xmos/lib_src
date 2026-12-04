# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Check both coefficient sets on the host C models and the generated VPU voice coefficients.

With the default (headroom) set, full-scale signals with intersample peaks must not saturate
and converting paths must attenuate by SRC_COEFS_HEADROOM_DB. With the absolute-level set
(SRC_COEFS_ABSOLUTE_LEVEL=1) the passband gain must be unity.
"""
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

TEST_DIR = Path(__file__).resolve().parent
REPO_DIR = TEST_DIR.parents[1]
LIB_DIR = REPO_DIR / "lib_src"
sys.path.insert(0, str(REPO_DIR / "python"))
import gen_headroom_coefs  # noqa: E402
from fixed_factor_vpu_voice import src_ff3_fir_gen, src_rat_fir_gen  # noqa: E402

HEADROOM_DB = gen_headroom_coefs.HEADROOM_DB
SR_LIST = (44100, 48000, 88200, 96000, 176400, 192000)
NUM_SAMPLES = 8190            # Multiple of 3 for the DS3 model
SAT_LEVEL = 0x7FFFFF00        # Largest 24-bit output; also below the 32-bit FF3 saturation level
FS4_FULL_SCALE = [2**31 - 1, 2**31 - 1, -2**31, -2**31]
TONE_HZ = 1000
TONE_AMPLITUDE = 0.5
LEVEL_TOL_DB = 0.05

# Model name: (include dirs, source globs), relative to TEST_DIR
MODELS = {
    "ssrc": (["ssrc_test/src/model", LIB_DIR / "src/multirate_hifi"],
             ["ssrc_test/src/model/*.c"]),
    "asrc": (["asrc_test/src/model", "asrc_test/src/model/api", "asrc_test/src/model/src",
              LIB_DIR / "src/multirate_hifi"],
             ["asrc_test/src/model/*.c", "asrc_test/src/model/src/*.c"]),
    "ds3": (["ds3_test/src/model", LIB_DIR / "src/fixed_factor_of_3_hifi/ds3"],
            ["ds3_test/src/model/*.c"]),
    "os3": (["os3_test/src/model", LIB_DIR / "src/fixed_factor_of_3_hifi/os3"],
            ["os3_test/src/model/*.c"]),
}


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    """Build every host model with both coefficient sets: {(name, absolute_level): binary}."""
    cc = shutil.which("cc") or shutil.which("gcc")
    assert cc, "No host C compiler found"
    out_dir = tmp_path_factory.mktemp("src_models")
    binaries = {}
    for name, (includes, globs) in MODELS.items():
        sources = [str(s) for g in globs for s in sorted(TEST_DIR.glob(g))]
        inc_flags = [f"-I{TEST_DIR / i}" for i in includes] + [f"-I{LIB_DIR / 'api'}"]
        for absolute in (0, 1):
            binary = out_dir / f"{name}_{absolute}"
            cmd = [cc, "-O2", "-w", "-D__int64=int64_t", f"-DSRC_COEFS_ABSOLUTE_LEVEL={absolute}",
                   *inc_flags, *sources, "-o", str(binary), "-lm"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            binaries[(name, absolute)] = binary
    return binaries


def write_dat(path, samples):
    path.write_text("\n".join(str(int(s)) for s in samples) + "\n")


def read_dat(path):
    return np.loadtxt(path, dtype=np.int64, ndmin=1)


def tone(rate, num_samples):
    n = np.arange(num_samples)
    return np.round(TONE_AMPLITUDE * (2**31 - 1) * np.sin(2 * np.pi * TONE_HZ * n / rate))


def fs4_pattern(num_samples):
    return np.resize(FS4_FULL_SCALE, num_samples)


def tone_level_db(samples, rate):
    """Level of the TONE_HZ component relative to the input tone, from a fit over the settled half."""
    y = samples[len(samples) // 2:].astype(np.float64)
    w = 2 * np.pi * TONE_HZ / rate * np.arange(len(y))
    basis = np.stack([np.sin(w), np.cos(w), np.ones_like(w)], axis=1)
    coef, *_ = np.linalg.lstsq(basis, y, rcond=None)
    return 20 * math.log10(math.hypot(coef[0], coef[1]) / (TONE_AMPLITUDE * (2**31 - 1)))


def settled_peak(samples):
    """Peak over the settled half; the abrupt full-scale onset is a step, not a passband signal."""
    return np.abs(samples[len(samples) // 2:]).max()


def run_model(binary, args, cwd):
    result = subprocess.run([str(binary), *args], input=" ", capture_output=True, text=True, cwd=cwd)
    assert result.returncode == 0 and "ERROR" not in result.stdout, result.stdout + result.stderr


def run_mrhf(models, src_type, absolute, sr_in, sr_out, tmp_path):
    """Run the fs/4 pattern on channel 0 and the tone on channel 1; return both outputs."""
    write_dat(tmp_path / "fs4.dat", fs4_pattern(NUM_SAMPLES))
    write_dat(tmp_path / "tone.dat", tone(sr_in, NUM_SAMPLES))
    args = ["-ifs4.dat", "-jtone.dat", f"-k{SR_LIST.index(sr_in)}", f"-q{SR_LIST.index(sr_out)}",
            "-oout0.dat", "-pout1.dat", "-d0", f"-l{NUM_SAMPLES}", "-n4"]
    if src_type == "asrc":
        args.append("-e1.000000")
    run_model(models[(src_type, absolute)], args, tmp_path)
    return read_dat(tmp_path / "out0.dat"), read_dat(tmp_path / "out1.dat")


@pytest.mark.main
@pytest.mark.parametrize("absolute", [0, 1])
@pytest.mark.parametrize("sr_out", SR_LIST)
@pytest.mark.parametrize("sr_in", SR_LIST)
@pytest.mark.parametrize("src_type", ["ssrc", "asrc"])
def test_mrhf_levels(models, src_type, absolute, sr_in, sr_out, tmp_path):
    fs4_out, tone_out = run_mrhf(models, src_type, absolute, sr_in, sr_out, tmp_path)
    bypass = src_type == "ssrc" and sr_in == sr_out
    expected_db = 0.0 if absolute or bypass else -HEADROOM_DB
    level_db = tone_level_db(tone_out, sr_out)
    assert abs(level_db - expected_db) < LEVEL_TOL_DB, f"level {level_db:.3f} dB, expected {expected_db} dB"
    if not absolute and not bypass:  # Bypass passes the full-scale input through unchanged
        peak = settled_peak(fs4_out)
        assert peak < SAT_LEVEL, f"full-scale fs/4 input saturated: peak {peak / 2**31:.4f}"


@pytest.mark.main
def test_mrhf_absolute_level_saturates(models, tmp_path):
    """The fs/4 pattern clips with the absolute-level set, so the headroom check can detect it."""
    fs4_out, _ = run_mrhf(models, "ssrc", 1, 44100, 48000, tmp_path)
    assert settled_peak(fs4_out) >= SAT_LEVEL


@pytest.mark.main
@pytest.mark.parametrize("absolute", [0, 1])
@pytest.mark.parametrize("src_type,rate_in,rate_out", [("ds3", 48000, 16000), ("os3", 16000, 48000)])
def test_ff3_levels(models, src_type, rate_in, rate_out, absolute, tmp_path):
    expected_db = 0.0 if absolute else -HEADROOM_DB
    write_dat(tmp_path / "tone.dat", tone(rate_in, NUM_SAMPLES))
    run_model(models[(src_type, absolute)], ["-itone.dat", "-oout.dat"], tmp_path)
    level_db = tone_level_db(read_dat(tmp_path / "out.dat"), rate_out)
    assert abs(level_db - expected_db) < LEVEL_TOL_DB, f"level {level_db:.3f} dB, expected {expected_db} dB"

    write_dat(tmp_path / "fs4.dat", fs4_pattern(NUM_SAMPLES))
    run_model(models[(src_type, absolute)], ["-ifs4.dat", "-oout.dat"], tmp_path)
    if not absolute:
        peak = settled_peak(read_dat(tmp_path / "out.dat"))
        assert peak < SAT_LEVEL, f"full-scale fs/4 input saturated: peak {peak / 2**31:.4f}"


def vpu_voice_peak(taps_fl, factor):
    """Worst-case intersample peak at the output of a polyphase stage with gain restored by factor."""
    return gen_headroom_coefs.worst_case_sine_peak(np.round(taps_fl * factor * 2**31), factor)


@pytest.mark.main
def test_vpu_voice_coefs():
    ff3_taps, _, _ = src_ff3_fir_gen.gen_coefs()
    rat_taps, *_ = src_rat_fir_gen.gen_coefs()
    for taps, factors in ((ff3_taps, (1, 3)), (rat_taps, (2, 3))):
        assert abs(20 * math.log10(taps.sum()) + HEADROOM_DB) < LEVEL_TOL_DB
        for factor in factors:
            assert vpu_voice_peak(taps, factor) < 1.0
    ff3_abs, _, _ = src_ff3_fir_gen.gen_coefs(gain=1.0)
    assert abs(20 * math.log10(ff3_abs.sum())) < LEVEL_TOL_DB
