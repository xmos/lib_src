# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Tests of the fixed factor of 3 HiFi SRCs on xsim, by test app:
  ds3   src_ds3, 48 kHz to 16 kHz, with the 3_144t_b filter
  os3   src_os3, 16 kHz to 48 kHz, with the 3_144t filter

The app converts the two int32 channels in in0.bin and in1.bin and writes out0.bin and out1.bin.
Both outputs must match the reference resampler (utils.ref_model).

The limits in the test cases are:
  atol   largest error against the reference, in LSB. The SRCs round each output once, to
         nearest; the margin covers the float64 reference.
  noise  power of the error against the reference, in dBFS: measured, rounded up to a whole dB.
"""
from dataclasses import dataclass
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal
import pytest

from lib_src import design
from lib_src.headroom import INT32_MAX, INT32_MIN
from utils import ref_model, stimulus
from utils.src_test_utils import build_host_app_xcommon_cmake, gen_golden, src_mrh_file_name_builder

pytestmark = pytest.mark.main

TEST_DIR = Path(__file__).parent
UTILS_DIR = TEST_DIR.parent / "utils"
FS_HIGH = 48000
FACTOR = 3
# Each block is one 16 kHz sample and three 48 kHz samples. Blocks of fs/4 input and of each DC
# level in the spec stimuli.
FS4_BLOCKS = 400
DC_BLOCKS = 200
# The table's gain at 1 kHz, without the upsampling gain, is unity within this
PASSBAND_TOL_DB = 0.05


@dataclass(frozen=True)
class Ff3:
    """The SRC in a test app."""
    fs_in: int
    fs_out: int
    # Natural-order Q30 prototype, with the upsampling gain included
    taps: np.ndarray
    # Samples per channel of the sine and intermodulation inputs
    signal_len: int

    @property
    def up(self):
        return FACTOR if self.fs_out == FS_HIGH else 1

    @property
    def down(self):
        """Input samples per block."""
        return FACTOR if self.fs_in == FS_HIGH else 1

    def ref(self, x):
        """ds3 computes its output when the last of a block's three input samples arrives."""
        return ref_model.resample(x, self.taps / 2**30, self.up, self.down, phase=self.down - 1)

    def branches(self):
        """The polyphase branches: the whole prototype for ds3, one per output phase for os3."""
        return [self.taps[p::self.up] for p in range(self.up)]

    def fs4(self, blocks):
        if self.down == 1:
            return stimulus.fs4_upsampler(blocks)
        return stimulus.fs4_downsampler(FACTOR, FACTOR * blocks)


# The tables hold the taps time-reversed
TAPS_DS3 = design.prototype(design.tables_3_hifi(design.lowpass_3_hifi("3_144t_b"))[0])[::-1]
TAPS_OS3 = design.prototype(design.tables_3_hifi(design.lowpass_3_hifi("3_144t"))[1], reverse=True)[::-1]

# The names are the test apps, <name>_test
SRCS = {
    "ds3": Ff3(FS_HIGH, 16000, TAPS_DS3.astype(np.int64), signal_len=768),
    "os3": Ff3(16000, FS_HIGH, TAPS_OS3.astype(np.int64), signal_len=100),
}


def case(*args):
    """A test case whose ID leaves out the limits, for example ``ds3``."""
    return pytest.param(*args, id="-".join(str(arg) for arg in args if isinstance(arg, str)))


def run_app(name, tmp_path, x0, x1):
    """Run the test app on channel inputs ``x0`` and ``x1``; returns its two outputs."""
    xe = TEST_DIR / f"{name}_test" / "bin" / f"{name}_test.xe"
    for ch, x in enumerate((x0, x1)):
        np.asarray(x, dtype=np.int32).tofile(tmp_path / f"in{ch}.bin")
    result = subprocess.run(["xsim", str(xe)], cwd=tmp_path, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    print(result.stdout)
    assert result.returncode == 0
    return [np.fromfile(tmp_path / f"out{ch}.bin", dtype=np.int32) for ch in range(2)]


def run(name, tmp_path, atol, x0, x1):
    """Run the test app and check its outputs against the reference within ``atol``; returns the
    outputs."""
    outputs = run_app(name, tmp_path, x0, x1)
    for ch, (out, x) in enumerate(zip(outputs, (x0, x1))):
        ref_model.assert_close(out, SRCS[name].ref(x), atol, f"channel {ch}")
    return outputs


def input_signals(name):
    """A 0 dBFS 1 kHz sine and a -6 dBFS 5 + 6 kHz intermodulation signal."""
    src = SRCS[name]
    files = src_mrh_file_name_builder().get_in_signal_pair(src.fs_in, name)
    return [np.loadtxt(UTILS_DIR / "src_input" / f, dtype=np.int64)[:src.signal_len] for f in files]


@pytest.mark.parametrize("name, atol, noise", [
    case("ds3", 0.501, -194),
    case("os3", 0.501, -194),
])
def test_hifi_ff3(name, atol, noise, tmp_path):
    """The sine and intermodulation signals match the reference and meet the noise limit."""
    x = input_signals(name)
    outputs = run(name, tmp_path, atol, *x)

    for ch, (out, x_ch) in enumerate(zip(outputs, x)):
        ref_model.assert_noise(out, SRCS[name].ref(x_ch), noise, f"channel {ch}")


@pytest.mark.parametrize("name, atol", [
    case("ds3", 0.501),
    case("os3", 0.501),
])
def test_hifi_ff3_spec_stimuli(name, atol, tmp_path):
    """fs/4, idle, DC and adversarial inputs match the reference, on one channel and negated on
    the other.

    ds3 gets the prototype's burst at each of the three input alignments, os3 each branch's burst.
    The outputs reach both clamps.
    """
    src = SRCS[name]
    x = np.concatenate([stimulus.spec_suite([], src.fs4(FS4_BLOCKS), src.down * DC_BLOCKS)]
                       + [stimulus.aligned_bursts(b, src.down) for b in src.branches()])
    x = stimulus.fit(x, len(x) - len(x) % src.down)
    outputs = run(name, tmp_path, atol, x, -x)

    for out in outputs:
        assert out.max() == INT32_MAX and out.min() == INT32_MIN


@pytest.mark.parametrize("name", ["ds3", "os3"])
def test_hifi_ff3_passband_gain(name):
    """The table's gain at 1 kHz, without the upsampling gain, is unity."""
    src = SRCS[name]
    response = signal.freqz(src.taps / 2**30 / src.up, worN=[1000], fs=FS_HIGH)[1][0]
    assert abs(20 * np.log10(np.abs(response))) < PASSBAND_TOL_DB


@pytest.mark.skip(reason="ds3 and os3 are compared with utils.ref_model; the C models are kept as a reference")
@pytest.mark.prepare
@pytest.mark.parametrize("name", ["ds3", "os3"])
def test_prepare(name):
    """Builds the C model and generates its golden signals on the host."""
    src = SRCS[name]
    gen_golden(build_host_app_xcommon_cmake(TEST_DIR / f"{name}_test"), name, src.signal_len,
               [src.fs_in], [src.fs_out], None)


@pytest.mark.skip(reason="ds3 and os3 are compared with utils.ref_model; the C models are kept as a reference")
@pytest.mark.parametrize("name", ["ds3", "os3"])
def test_hifi_ff3_c_model(name, tmp_path):
    """The sine and intermodulation signals match the C model's golden signals exactly."""
    src = SRCS[name]
    outputs = run_app(name, tmp_path, *input_signals(name))
    files = src_mrh_file_name_builder().get_out_signal_pair(src.fs_in, src.fs_out, name, "golden")
    for out, f in zip(outputs, files):
        golden = np.loadtxt(UTILS_DIR / "src_output" / name / f, dtype=np.int64)
        np.testing.assert_array_equal(out, golden[:len(out)])
