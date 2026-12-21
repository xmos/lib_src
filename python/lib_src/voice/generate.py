# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate the voice SRC coefficient files.

The filter is named ``<factor>_<num_taps>t``. ``<factor>`` is ``3`` or the rational
factor ``3_2``. Each call writes ``coeffs_src_<filter>.c`` and ``.h``.
For the factor of 3 the files hold the ``coeffs_src_ds_3_<num_taps>t`` and
``coeffs_src_us_3_<num_taps>t`` tables, for the rational factor
``coeffs_src_ds_2_3_<num_taps>t`` and ``coeffs_src_us_3_2_<num_taps>t``.

Examples::

    # Factor of 3, 96 taps
    python -m lib_src.voice.generate 3_96t -o <output_dir>

    # Factor of 3, 72 taps
    python -m lib_src.voice.generate 3_72t -o <output_dir>

    # Rational factor 2/3 and 3/2, 96 taps
    python -m lib_src.voice.generate 3_2_96t -o <output_dir>

    # Rational factor 2/3 and 3/2, 48 taps
    python -m lib_src.voice.generate 3_2_48t -o <output_dir>
"""
import argparse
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
    file_name = f"coeffs_src_{filter_name}"
    cmd = f"python -m lib_src.voice.generate {filter_name} -o <output_dir>"
    years = "2023-2026"

    if filter_name in ("3_96t", "3_72t"):
        fs = design.FS_3
        num_taps = 96 if filter_name == "3_96t" else 72
        if num_taps == 72:
            years = "2016-2026"
        taps = design.lowpass_3(num_taps)
        ds, us = design.tables_3(num_taps)
        tables = [
            (f"coeffs_src_ds_{filter_name}", ds,
             f"q30 coefficients for the 48 -> 16 kHz src_ds_{filter_name}"),
            (f"coeffs_src_us_{filter_name}", us,
             f"q30 coefficients for the 16 -> 48 kHz src_us_{filter_name}, "
             "including the x3 upsampling gain"),
        ]
    elif filter_name == "3_2_96t":
        fs = design.FS_2_3
        taps = design.lowpass_2_3()
        ds, us = design.tables_2_3()
        tables = [
            ("coeffs_src_ds_2_3_96t", ds,
             "q30 coefficients for the 48 -> 32 kHz src_ds_2_3_96t, "
             "including the x2 interpolation gain"),
            ("coeffs_src_us_3_2_96t", us,
             "q30 coefficients for the 32 -> 48 kHz src_us_3_2_96t, "
             "including the x3 upsampling gain"),
        ]
    elif filter_name == "3_2_48t":
        fs = design.FS_2_3
        taps = design.lowpass_2_3_48t()
        ds, us = design.tables_2_3_48t()
        tables = [
            ("coeffs_src_ds_2_3_48t", ds,
             "q30 coefficients for the 48 -> 32 kHz src_ds_2_3_48t, "
             "including the x2 interpolation gain"),
            ("coeffs_src_us_3_2_48t", us,
             "q30 coefficients for the 32 -> 48 kHz src_us_3_2_48t, "
             "including the x3 upsampling gain"),
        ]
    else:
        raise ValueError(f"{filter_name} is not one of {', '.join(LIBRARY_FILTERS)}")

    for _, table, _ in tables:
        design.check_vpu_table(table)

    codegen.write_coeffs_files(output_dir, file_name, tables, cmd, years)
    return taps, fs, file_name


# The filters lib_src holds in src/fixed_ratio_voice
LIBRARY_FILTERS = ["3_96t", "3_72t", "3_2_96t", "3_2_48t"]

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
    parser.add_argument("filter", choices=LIBRARY_FILTERS, help="<factor>_<num_taps>t")
    parser.add_argument("--output_dir", "-o", required=True, help="output directory")
    parser.add_argument("--gen_plots", "-gp", action="store_true", help="also save response plots")

    args = parser.parse_args(argv)
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    taps, fs, name = generate(args.filter, args.output_dir)
    if args.gen_plots:
        plot_response(taps, fs, name, args.output_dir)


if __name__ == "__main__":
    main()
