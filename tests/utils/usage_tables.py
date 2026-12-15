# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Reference measurements and the RST resource usage tables rendered from them.

The MIPS and memory tests compare their measurements with a committed JSON
reference. Running them with ``--update`` rewrites the JSON and the RST tables
next to it, which the documentation includes directly.
"""

import json
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path


TESTS_DIR = Path(__file__).resolve().parents[1]
MIPS_DIR = TESTS_DIR / "sim_tests" / "mips_tables"
MIPS_REFERENCE = MIPS_DIR / "lib_src_mips.json"
MEMORY_DIR = TESTS_DIR / "firmware" / "test_memory_usage" / "tables"
MEMORY_REFERENCE = MEMORY_DIR / "lib_src_memory.json"
# Every run writes its measurements, merged with the reference, here for CI.
MEASURED = "measured"

# Allowed differences from the reference before a test fails.
# Thread cycles per 100 MHz reference timer tick, as max_mips_fron_std_out
# assumes (600 MHz core, five logical cores).
CYCLES_PER_TICK = 600 / 100 / 5
# Code alignment alone can move a fixed ratio call by up to 2 thread cycles.
CYCLES_TOLERANCE = 2
MEMORY_TOLERANCE = 32

RATES = (44100, 48000, 88200, 96000, 176400, 192000)
DEVIATIONS = ("0.990099", "1.000000", "1.009999")
PROFILES = ("scalar", "vpu")
MRHF_TABLES = (
    ("xs3a", "scalar",
     "Scalar (xcore-200, XS3 and VX4 without VPU; XS3 measurements)"),
    ("xs3a", "vpu", "XS3 VPU"),
    ("vx4b", "vpu", "VX4 VPU"),
)

# Fixed ratio SRC functions are called a whole number of times per 16 kHz
# frame (one 16 kHz or two 32 kHz samples, three 48 kHz samples).
FRAME_RATE = 16000
# Measured call: (calls it makes per 16 kHz frame, conversion)
FIXED_HIFI = (
    ("src_ds3_proc", (("src_ds3_proc", 1),),
     "48 kHz to 16 kHz (``src_ds3``)"),
    ("src_os3_frame", (("src_os3_input", 1), ("src_os3_proc", 3)),
     "16 kHz to 48 kHz (``src_os3``)"),
)
# The 72 tap voice SRC built with SRC_USE_VPU=0
SCALAR_VOICE_SUITE = "fixed_voice_scalar"
SCALAR_VOICE = (
    ("src_ff3_72t_ds", 1),
    ("src_ff3_72t_us", 1),
)
SCALAR_VOICE_CONVERSIONS = (
    ("48 kHz to 16 kHz (``src_ff3_72t_ds``)", ("src_ff3_72t_ds",)),
    ("16 kHz to 48 kHz (``src_ff3_72t_us``)", ("src_ff3_72t_us",)),
)
VPU_VOICE = (
    ("src_ff3_72t_ds", "48 kHz to 16 kHz"),
    ("src_ff3_72t_us", "16 kHz to 48 kHz"),
    ("src_ff3_96t_ds", "48 kHz to 16 kHz"),
    ("src_ff3_96t_us", "16 kHz to 48 kHz"),
    ("src_rat_2_3_96t_ds", "48 kHz to 32 kHz"),
    ("src_rat_3_2_96t_us", "32 kHz to 48 kHz"),
)
# The (suite, call) results each fixed ratio MIPS run must produce
FIXED_RATIO_CALLS = {
    "xs2a": {("fixed_hifi", name) for name, _, _ in FIXED_HIFI}
    | {(SCALAR_VOICE_SUITE, name) for name, _ in SCALAR_VOICE},
}
FIXED_RATIO_CALLS["xs3a"] = FIXED_RATIO_CALLS["xs2a"] | {
    ("fixed_voice", name) for name, _ in VPU_VOICE
}

MEMORY_FIELDS = ("stack", "code", "data")
MEMORY_PROFILES = (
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
MEMORY_TABLES = {
    "ssrc_memory_table.rst": ("ssrc_scalar", "ssrc_vpu"),
    "asrc_memory_table.rst": ("asrc_scalar", "asrc_vpu"),
    "fixed_hifi_memory_table.rst": ("fixed_ds3", "fixed_os3"),
    "fixed_voice_memory_table.rst": ("fixed_voice",),
    "fixed_vpu_memory_table.rst": ("fixed_vpu_poly",),
    "async_fifo_memory_table.rst": ("async_fifo",),
    "asrc_task_memory_table.rst": ("asrc_task",),
}


def add_update_option(parser):
    """Register --update once, from whichever conftests pytest loads."""
    try:
        parser.addoption(
            "--update",
            action="store_true",
            help=("Rewrite the reference JSON and RST resource usage tables "
                  "from this run's measurements instead of checking them."),
        )
    except ValueError:
        pass


def mrhf_tolerance(input_rate):
    """Return one reference timer tick per input sample in MHz.

    The ASRC/SSRC MHz is a per-block peak, whose timer reading can differ by
    one tick between runs. 0.001 covers the values' rounding to 3 decimals.
    """
    return CYCLES_PER_TICK * input_rate / 1e6 + 0.001


def mrhf_key(input_rate, output_rate, deviation, profile):
    """Return the reference key of one ASRC or SSRC configuration."""
    parts = [str(input_rate), str(output_rate)]
    if deviation is not None:
        parts.append(deviation)
    return "_".join(parts + [profile])


def lookup(reference, *keys):
    """Return a nested reference value, naming the first missing key."""
    value = reference
    for depth, key in enumerate(keys):
        if not isinstance(value, dict) or key not in value:
            path = "/".join(str(k) for k in keys[:depth + 1])
            raise KeyError(f"{path} is not in the reference")
        value = value[key]
    return value


def render_mrhf_table(src_type, architecture, profile, title, results, index):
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
    deviations = DEVIATIONS if src_type == "asrc" else (None,)
    for input_rate in RATES:
        lines.append(f"   * - {input_rate / 1000:g} kHz")
        for output_rate in RATES:
            peak = max(
                Decimal(str(lookup(results, mrhf_key(
                    input_rate, output_rate, deviation, profile))))
                for deviation in deviations
            )
            rounded = peak.to_integral_value(rounding=ROUND_CEILING)
            lines.append(f"     - {rounded}")
    return "\n".join(lines)


def render_mrhf(src_type, reference):
    tables = [
        render_mrhf_table(
            src_type, architecture, profile, title,
            lookup(reference, src_type, architecture), index,
        )
        for index, (architecture, profile, title) in enumerate(MRHF_TABLES)
    ]
    return "\n\n".join(tables)


def frame_mhz(cycles):
    """Return MHz per channel for cycles spent per 16 kHz frame."""
    mhz = cycles * FRAME_RATE / Decimal(1000000)
    return mhz.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def whole_cycles(cycles):
    """Return cycles rounded to the nearest whole cycle for display."""
    return cycles.to_integral_value(rounding=ROUND_HALF_UP)


def fixed_cycles(reference, suite, architecture, name):
    return Decimal(str(lookup(reference, suite, architecture, name)))


def voice_cycles(reference, architecture, name):
    return fixed_cycles(reference, "fixed_voice", architecture, name)


def scalar_voice_cycles(reference, architecture, name):
    return fixed_cycles(reference, SCALAR_VOICE_SUITE, architecture, name)


def render_fixed_voice(reference):
    calls = dict(SCALAR_VOICE)
    lines = [
        ".. _fig_fixed_voice_mhz:",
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
                calls[name] * scalar_voice_cycles(reference, architecture, name)
                for name in names
            )
            lines.append(f"     - {frame_mhz(cycles)}")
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
            f"     - {whole_cycles(scalar_voice_cycles(reference, arch, name))}"
            for arch in ("xs2a", "xs3a")
        )
    return "\n".join(lines)


def render_fixed_vpu(reference):
    lines = [
        ".. _fig_fixed_vpu_mhz:",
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
        cycles = voice_cycles(reference, "xs3a", name)
        lines.extend((
            f"   * - ``{name}``",
            f"     - {conversion}",
            f"     - {whole_cycles(cycles)}",
            f"     - {frame_mhz(cycles)}",
        ))
    return "\n".join(lines)


def render_fixed_hifi(reference):
    def cycles(architecture, name):
        return fixed_cycles(reference, "fixed_hifi", architecture, name)

    lines = [
        ".. _fig_fixed_hifi_mhz:",
        "",
        ".. list-table:: HiFi fixed ratio SRC usage per channel (MHz): "
        "Scalar (xcore-200 and XS3)",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 46 27 27",
        "",
        "   * - Conversion",
        "     - xcore-200",
        "     - XS3",
    ]
    for (name, _, conversion) in FIXED_HIFI:
        lines.append(f"   * - {conversion}")
        lines.extend(
            f"     - {frame_mhz(cycles(architecture, name))}"
            for architecture in ("xs2a", "xs3a")
        )
    lines.extend((
        "",
        ".. list-table:: HiFi fixed ratio SRC thread cycles per 16 kHz frame: "
        "Scalar (xcore-200 and XS3)",
        "   :header-rows: 1",
        "   :width: 100%",
        "   :widths: 46 18 18 18",
        "",
        "   * - Functions",
        "     - Calls per 16 kHz frame",
        "     - xcore-200",
        "     - XS3",
    ))
    for (name, calls, _) in FIXED_HIFI:
        functions, counts = zip(*calls)
        lines.extend((
            "   * - " + " and ".join(f"``{f}``" for f in functions),
            "     - " + " and ".join(str(count) for count in counts),
        ))
        lines.extend(
            f"     - {whole_cycles(cycles(architecture, name))}"
            for architecture in ("xs2a", "xs3a")
        )
    return "\n".join(lines)


MIPS_TABLES = {
    "asrc_mips_table.rst": lambda reference: render_mrhf("asrc", reference),
    "ssrc_mips_table.rst": lambda reference: render_mrhf("ssrc", reference),
    "fixed_hifi_mips_table.rst": render_fixed_hifi,
    "fixed_voice_mips_table.rst": render_fixed_voice,
    "fixed_vpu_mips_table.rst": render_fixed_vpu,
}


def render_memory_table(reference, profiles):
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
    labels = dict(MEMORY_PROFILES)
    for profile in profiles:
        baseline = f"baseline_{profile}"
        deltas = {
            field: lookup(reference, profile, field)
            - lookup(reference, baseline, field)
            for field in MEMORY_FIELDS
        }
        if any(value < 0 for value in deltas.values()):
            raise ValueError(
                f"{profile}: memory usage is below its {baseline} baseline"
            )
        lines.extend((
            f"   * - {labels[profile]}",
            f"     - {deltas['code']}",
            f"     - {deltas['stack']}",
            f"     - {deltas['data']}",
            f"     - {sum(deltas.values())}",
        ))
    return "\n".join(lines)


MEMORY_RENDERERS = {
    name: (lambda reference, profiles=profiles:
           render_memory_table(reference, profiles))
    for name, profiles in MEMORY_TABLES.items()
}


def render_tables(reference, renderers):
    """Render every table whose data is complete; return texts and errors."""
    tables, errors = {}, []
    for name, render in renderers.items():
        try:
            tables[name] = render(reference) + "\n"
        except KeyError as error:
            errors.append(f"{name}: {error.args[0]}")
    return tables, errors


def load_reference(path):
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def merge(reference, measured):
    """Return the reference updated with measured values, keeping others."""
    merged = json.loads(json.dumps(reference))

    def update(target, source):
        for key, value in source.items():
            if isinstance(value, dict):
                update(target.setdefault(key, {}), value)
            else:
                target[key] = value

    update(merged, measured)
    return merged


def write_reference(directory, json_name, reference, renderers):
    """Write the reference JSON and the tables rendered from it.

    Returns the names of tables that could not be rendered because the
    reference lacks some of their values.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / json_name).write_text(
        json.dumps(reference, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tables, errors = render_tables(reference, renderers)
    for name, text in tables.items():
        (directory / name).write_text(text, encoding="utf-8")
    return errors


def record_mips(request, suite, architecture, key, value):
    """Record a MIPS measurement for the sim_tests conftest to collect.

    The conftest writes the measured and, with --update, the committed
    reference and tables.
    """
    request.node.user_properties.append(
        ("src_mips", (suite, architecture, key, value))
    )


def mips_error(request, suite, architecture, key, value, tolerance):
    """Return an error if a MIPS measurement is off the reference."""
    if request.config.getoption("--update", default=False):
        return None
    return check_value(
        f"{suite} {architecture} {key}", value,
        load_reference(MIPS_REFERENCE), (suite, architecture, key),
        tolerance, Path(request.node.path).name,
    )


def record_and_check(request, suite, architecture, key, value, tolerance):
    """Record a MIPS measurement and fail if it is off the reference."""
    record_mips(request, suite, architecture, key, value)
    error = mips_error(request, suite, architecture, key, value, tolerance)
    assert error is None, error


def check_value(name, measured, reference, keys, tolerance, test_file):
    """Return an error message if a measurement is off the reference."""
    try:
        expected = lookup(reference, *keys)
    except KeyError as error:
        return (
            f"{name}: {error.args[0]}. Run 'pytest {test_file} --update' "
            "to add it."
        )
    if abs(measured - expected) > tolerance:
        return (
            f"{name}: measured {measured} is more than {tolerance} from the "
            f"reference {expected}. If this is expected, run "
            f"'pytest {test_file} --update' and commit the updated JSON and "
            "RST files."
        )
    return None
