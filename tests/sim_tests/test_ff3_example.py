# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

import os
from pathlib import Path
import struct
import subprocess
import wave

import numpy as np
import pytest


SAMPLE_RATE = 16000
CHANNELS = 4
DURATION_MS = 20
FRAMES = SAMPLE_RATE * DURATION_MS // 1000
SAMPLE_WIDTH = 4
AMPLITUDE = 0.9
TONE_SPACING_HZ = 1000
FULL_SCALE = (1 << 31) - 1
OUTPUT_SETTLED_FRAME = 96
OUTPUT_PHASE_OFFSET = 1  # Samples at SAMPLE_RATE (62.5 us each); tone phase only, as a 16-sample period hides the real delay of 47 samples (47 mod 16 = 15, i.e. -1)
INPUT_TOLERANCE = 1 # One bit due to float vs int32_t
OUTPUT_TOLERANCE = 8  # Observed max error is 7.2 LSB for the 1Q31 value after gain compensation after passing through up and down sampling filters.
GAIN_COMPENSATION_PER_CHANNEL = [0.99870157, 1.00046819, 1.00049196, 0.99882861]  # To account for frequency response curve of filter.
# OS3 and DS3 each apply SRC_COEFS_HEADROOM_DB: ratio of the headroom to the absolute-level round-trip response
HEADROOM_GAIN_PER_CHANNEL = [0.4897788205, 0.4897788191, 0.4897788193, 0.4897788196]
APP_DIR = Path(__file__).resolve().parents[2] / "examples" / "app_ff3"
EXAMPLE_EXECUTABLE = APP_DIR / "bin" / "app_ff3.xe"


@pytest.mark.prepare
def test_prepare_ff3_example(tmp_path_factory):
    build = tmp_path_factory.mktemp("ff3-example-build")
    target = os.environ.get("FF3_EXAMPLE_TARGET", "XK-EVK-XU316")
    subprocess.run(
        ["cmake", "-G", "Unix Makefiles", "-S", str(APP_DIR), "-B", str(build),
         f"-DAPP_HW_TARGET={target}"],
        check=True,
    )
    subprocess.run(["xmake", "-C", str(build), "-j4"], check=True)
    assert EXAMPLE_EXECUTABLE.is_file(), f"Executable {EXAMPLE_EXECUTABLE} doesn't exist"


@pytest.mark.main
def test_ff3_example(tmp_path):
    assert EXAMPLE_EXECUTABLE.is_file(), (
        f"Executable {EXAMPLE_EXECUTABLE} doesn't exist; run the prepare tests first"
    )
    result = subprocess.run(
        ["xsim", "--max-cycles", "10000000", str(EXAMPLE_EXECUTABLE)],
        cwd=tmp_path, capture_output=True, text=True, timeout=360,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"Complete: {FRAMES} frames" in result.stdout

    for name in ("input", "output"):
        print(name)
        with wave.open(str(tmp_path / f"{name}.wav"), "rb") as wav:
            assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth(),
                    wav.getnframes()) == (SAMPLE_RATE, CHANNELS, SAMPLE_WIDTH, FRAMES)
            samples = struct.unpack(f"<{FRAMES * CHANNELS}i", wav.readframes(FRAMES))
        data = np.array(samples, dtype=np.float64).reshape(FRAMES, CHANNELS)
        for channel in range(CHANNELS):
            start = 0 if name == "input" else OUTPUT_SETTLED_FRAME
            # The settled round trip shifts the 16-sample base period by one.
            phase_offset = 0 if name == "input" else OUTPUT_PHASE_OFFSET
            tolerance = INPUT_TOLERANCE if name == "input" else OUTPUT_TOLERANCE
            gain = 1.0 if name == "input" else (GAIN_COMPENSATION_PER_CHANNEL[channel]
                                                * HEADROOM_GAIN_PER_CHANNEL[channel])
            frames = np.arange(start, FRAMES)
            expected = gain * AMPLITUDE * FULL_SCALE * np.sin(
                2 * np.pi * TONE_SPACING_HZ * (channel + 1)
                * (frames + phase_offset) / SAMPLE_RATE
            )
            actual = data[start:, channel]
            assert np.isclose(actual, expected, rtol=0, atol=tolerance).all(), (
                f"{name} channel {channel}: max error "
                f"{np.max(np.abs(actual - expected)):.2f} exceeds {tolerance}"
            )
