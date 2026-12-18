# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

from pathlib import Path
import struct
import subprocess
import wave

import numpy as np
import pytest
from scipy import signal

from lib_src import design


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
INPUT_TOLERANCE = 0.501  # The generator rounds the sine to int32; the margin covers float64
OUTPUT_TOLERANCE = 2  # Max error 1.18 LSB measured: the rounding of the input and of each SRC's output
APP_DIR = Path(__file__).resolve().parents[2] / "examples" / "app_ff3"
EXAMPLE_EXECUTABLE = APP_DIR / "bin" / "app_ff3.xe"


def round_trip_gain(freq):
    """Gain at ``freq`` of src_os3 then src_ds3, from the default tables the library uses."""
    ds = design.prototype(design.tables_3_hifi(design.lowpass_3_hifi("3_144t_b"))[0], reverse=True)
    us = design.prototype(design.tables_3_hifi(design.lowpass_3_hifi("3_144t"))[1], reverse=True)
    response = (signal.freqz(us / 2**30 / 3, worN=[freq], fs=3 * SAMPLE_RATE)[1]
                * signal.freqz(ds / 2**30, worN=[freq], fs=3 * SAMPLE_RATE)[1])
    return np.abs(response[0])


@pytest.mark.main
def test_ff3_example(tmp_path):
    assert EXAMPLE_EXECUTABLE.is_file(), (
        f"Executable {EXAMPLE_EXECUTABLE} doesn't exist; build the examples first"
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
            freq = TONE_SPACING_HZ * (channel + 1)
            gain = 1.0 if name == "input" else round_trip_gain(freq)
            frames = np.arange(start, FRAMES)
            expected = gain * AMPLITUDE * FULL_SCALE * np.sin(
                2 * np.pi * freq * (frames + phase_offset) / SAMPLE_RATE
            )
            actual = data[start:, channel]
            assert np.isclose(actual, expected, rtol=0, atol=tolerance).all(), (
                f"{name} channel {channel}: max error "
                f"{np.max(np.abs(actual - expected)):.2f} exceeds {tolerance}"
            )
