# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Generate the coefficient files of a fixed ratio SRC filter.

The filter is named ``<factor>_<num_taps>t``, with a ``_b`` suffix for the second HiFi filter.
``<factor>`` is ``3`` or the rational factor ``3_2``. Each call writes
``coeffs_src_<filter>.c`` and ``.h``. For the factor of 3 the files hold the
``coeffs_src_ds_<filter>`` and ``coeffs_src_us_<filter>`` tables, for the rational factor
``coeffs_src_ds_2_3_96t`` and ``coeffs_src_us_3_2_96t``.

Examples::

    # Factor of 3, 144 taps (HiFi)
    python -m lib_src.generate 3_144t -o <output_dir>

    # Factor of 3, 96 taps
    python -m lib_src.generate 3_96t -o <output_dir>

    # Factor of 3, 72 taps
    python -m lib_src.generate 3_72t -o <output_dir>

    # Rational factor 2/3 and 3/2, 96 taps
    python -m lib_src.generate 3_2_96t -o <output_dir>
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
    cmd = f"python -m lib_src.generate {filter_name} -o <output_dir>"
    years = "2023-2026"

    if filter_name in ("3_96t", "3_72t"):
        fs = design.FS_3
        num_taps = 96 if filter_name == "3_96t" else 72
        if num_taps == 72:
            years = "2016-2026"
        taps = design.lowpass_3(num_taps)
        ds, us = design.tables_3(taps)
        tables = [
            (f"coeffs_src_ds_{filter_name}", ds,
             f"q30 coefficients for the 48 -> 16 kHz src_ds_{filter_name}"),
            (f"coeffs_src_us_{filter_name}", us,
             f"q30 coefficients for the 16 -> 48 kHz src_us_{filter_name}, "
             "including the x3 upsampling gain"),
        ]
    elif filter_name in design.BANDS_3_HIFI:
        fs = design.FS_3
        years = "2026"
        taps = design.lowpass_3_hifi(filter_name)
        ds, us = design.tables_3_hifi(taps)
        tables = [
            (f"coeffs_src_ds_{filter_name}", ds, "q30 coefficients for src_ds3"),
            (f"coeffs_src_us_{filter_name}", us,
             "q30 coefficients for src_os3, including the x3 upsampling gain"),
        ]
    elif filter_name == "3_2_96t":
        fs = design.FS_2_3
        taps = design.lowpass_2_3()
        ds, us = design.tables_2_3(taps)
        tables = [
            ("coeffs_src_ds_2_3_96t", ds,
             "q30 coefficients for the 48 -> 32 kHz src_ds_2_3_96t, "
             "including the x2 interpolation gain"),
            ("coeffs_src_us_3_2_96t", us,
             "q30 coefficients for the 32 -> 48 kHz src_us_3_2_96t, "
             "including the x3 upsampling gain"),
        ]
    else:
        raise ValueError(f"{filter_name} is not one of {', '.join(LIBRARY_FILTERS)}")

    codegen.write_coeffs_files(output_dir, file_name, tables, cmd, years)
    return taps, fs, file_name


# The filters lib_src holds, and their directory in lib_src/src
LIBRARY_FILTERS = {
    "3_144t": "fixed_factor_of_3_hifi",
    "3_144t_b": "fixed_factor_of_3_hifi",
    "3_96t": "fixed_ratio_voice",
    "3_72t": "fixed_ratio_voice",
    "3_2_96t": "fixed_ratio_voice",
}

LIBRARY_FILES = [f"{directory}/coeffs_src_{f}{ext}"
                 for f, directory in LIBRARY_FILTERS.items() for ext in (".c", ".h")]


def write_library_files(src_dir):
    """Write the coefficient files of lib_src under ``src_dir`` (lib_src/src or a mirror)."""
    for filter_name, directory in LIBRARY_FILTERS.items():
        generate(filter_name, Path(src_dir) / directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate the coefficient files of a filter")
    parser.add_argument("filter", choices=LIBRARY_FILTERS, help="<factor>_<num_taps>t[_b]")
    parser.add_argument("--output_dir", "-o", required=True, help="output directory")
    parser.add_argument("--gen_plots", "-gp", action="store_true", help="also save response plots")

    args = parser.parse_args(argv)
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    taps, fs, name = generate(args.filter, args.output_dir)
    if args.gen_plots:
        plot_response(taps, fs, name, args.output_dir)


if __name__ == "__main__":
    main()
