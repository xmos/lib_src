# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate the voice SRC coefficient files.

The filter is named ``<factor>_<num_taps>t_<window>``. ``<factor>`` is ``3``
or the rational factor ``3_2``. Each call writes ``coeffs_src_<filter>.c`` and ``.h``.
For the factor of 3 the downsampler and upsampler share one table,
``coeffs_src_ds_3_<num_taps>t_<window>``, and the header defines
``coeffs_src_us_3_<num_taps>t_<window>`` as an alias. For the rational factor the
files hold the ``coeffs_src_ds_2_3_<num_taps>t_<window>`` and
``coeffs_src_us_3_2_<num_taps>t_<window>`` tables.

Examples::

    # Factor of 3, 96 taps, Kaiser (lib_src/src/fixed_ratio_voice)
    python -m lib_src.voice.generate 3_96t_kaiser -o <output_dir>

    # Factor of 3, 72 taps, Remez (lib_src/src/fixed_ratio_voice)
    python -m lib_src.voice.generate 3_72t_remez -o <output_dir>

    # Rational factor 2/3 and 3/2, 96 taps, Kaiser (lib_src/src/fixed_ratio_voice)
    python -m lib_src.voice.generate 3_2_96t_kaiser -o <output_dir>
"""
import argparse
import re
from pathlib import Path

import numpy as np

from . import codegen, design


def plot_response(taps, fs, name, output_dir):
    """Save full-band and passband magnitude response plots as PNG files."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import signal

    w, h = signal.freqz(taps, worN=8192, fs=fs)
    mag_db = 20 * np.log10(np.abs(h) + 1e-20)
    for suffix, ylim, xmax in (("", None, 0.5 * fs), ("_pb", (-0.2, 0.2), 0.25 * fs)):
        fig = plt.figure()
        plt.plot(w, mag_db)
        plt.xlim(0, xmax)
        if ylim:
            plt.ylim(*ylim)
        plt.grid(True)
        plt.xlabel("Frequency (Hz)")
        plt.ylabel("Gain (dB)")
        plt.title(name + suffix)
        fig.savefig(Path(output_dir) / f"{name}{suffix}.png", dpi=200)
        plt.close(fig)


def generate(filter_name, output_dir):
    """Write the coefficient files for ``filter_name``. Returns (taps, fs, file name)."""
    m = re.fullmatch(r"(\d+(?:_\d+)?)_(\d+)t_(kaiser|remez)", filter_name)
    if not m:
        raise ValueError(f"{filter_name} is not <factor>_<num_taps>t_<kaiser|remez>")
    factor, num_taps, window = m.group(1), int(m.group(2)), m.group(3)
    file_name = f"coeffs_src_{filter_name}"
    cmd = f"python -m lib_src.voice.generate {filter_name} -o <output_dir>"
    years = "2023-2026"

    if factor == "3":
        fs = design.FS_3
        if window == "kaiser":
            taps = design.kaiser_3(num_taps)
            coeffs = design.coeffs_3_q30(taps)
        elif num_taps == design.NUM_TAPS_3_REMEZ:
            taps = design.remez_3()
            # coeffs_3_72t_remez_q30 checks the range of the scalar implementation
            coeffs = design.coeffs_3_72t_remez_q30(taps)["coeffs"]
            years = "2016-2026"
        else:
            raise ValueError(f"{filter_name}: the Remez design has {design.NUM_TAPS_3_REMEZ} taps")
        design.check_table_3(coeffs)
        suffix = f"{num_taps}t_{window}"
        description = (f"q30 coefficients for the 48 <-> 16 kHz src_ds_3_{num_taps}t "
                       f"and src_us_3_{num_taps}t")
        tables = [(f"coeffs_src_ds_3_{suffix}", coeffs, description, f"coeffs_src_us_3_{suffix}")]
    elif factor == "3_2" and window == "kaiser":
        fs = design.FS_2_3
        taps = design.kaiser_2_3(num_taps)
        ds, us = design.coeffs_2_3_q30(taps), design.coeffs_3_2_q30(taps)
        for table in (ds, us):
            design.check_table_2_3(table)
        tables = [
            (f"coeffs_src_ds_2_3_{num_taps}t_{window}", ds,
             f"q30 coefficients for the 48 -> 32 kHz src_ds_2_3_{num_taps}t, "
             "including the x2 interpolation gain", None),
            (f"coeffs_src_us_3_2_{num_taps}t_{window}", us,
             f"q30 coefficients for the 32 -> 48 kHz src_us_3_2_{num_taps}t, "
             "including the x3 upsampling gain", None),
        ]
    else:
        raise ValueError(f"{filter_name}: no {window} design for factor {factor}")

    codegen.write_coeffs_files(output_dir, file_name, tables, cmd, years)
    return taps, fs, file_name


# The filters lib_src holds in src/fixed_ratio_voice
LIBRARY_FILTERS = ["3_96t_kaiser", "3_72t_remez", "3_2_96t_kaiser"]

LIBRARY_FILES = [f"fixed_ratio_voice/coeffs_src_{f}{ext}"
                 for f in LIBRARY_FILTERS for ext in (".c", ".h")]


def write_library_files(src_dir):
    """Write the voice coefficient files of lib_src under ``src_dir`` (lib_src/src or a mirror)."""
    output_dir = Path(src_dir) / "fixed_ratio_voice"
    output_dir.mkdir(parents=True, exist_ok=True)
    for filter_name in LIBRARY_FILTERS:
        generate(filter_name, output_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate voice SRC coefficient files")
    parser.add_argument("filter", help="<factor>_<num_taps>t_<window>, e.g. 3_96t_kaiser")
    parser.add_argument("--output_dir", "-o", required=True, help="output directory")
    parser.add_argument("--gen_plots", "-gp", action="store_true", help="also save response plots")

    args = parser.parse_args(argv)
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    try:
        taps, fs, name = generate(args.filter, args.output_dir)
    except ValueError as e:
        parser.error(str(e))
    if args.gen_plots:
        plot_response(taps, fs, name, args.output_dir)


if __name__ == "__main__":
    main()
