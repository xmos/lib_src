INTRODUCTION
============

This folder includes a python script which runs the C emulators for the ASRC, SSRC, OS3 and DS3 modules.
For each model test signals are injected - both a single tone to test the THD performance and a range of tones to
observe roll-off at the top of the band. Using an un-windowed FFT the SNR and THD is calculated.
The logs are scraped to extract MIPS and utilization where supported.

Tests are run for all suported input and output sample freqencies, and for worst case frequency deviation.
Note that not all modules support all input scenarios due to input and output rate specifications - these cases are ignored.

The result of this script is the generation an `rst` file which is included into the documentation,
incorporating a full set of charts and summary table.



REQUIREMENTS
============

Python 3.9 or above. Make sure the dependencies listed in lib_src/requirements.txt are installed.

	cd ../../
	pip install -r requirements.txt



To run the script, first build the xcore test app, then:

	cd ../../tests/hw_tests/asrc_test_xscope_fileio
	cmake -G "Unix Makefiles" -B build
	xmake -C build
	cd ../../../doc/python
	python3 doc_asrc.py


By default, this will create a "_build" folder, containing sub-folders:
	./input		all generated test files
	./expected	simulation output from the models
	./output	plots and a csv format log file
	./rst		a single rst file which incorporates all the plots and log file as a table

RESOURCE USAGE DOCUMENTATION
============================

The MIPS and memory tables in the documentation are committed RST files that
the tests write, and the documentation includes them directly:

	tests/sim_tests/mips_tables/                 MIPS (lib_src_mips.json)
	tests/firmware/test_memory_usage/tables/     XS3 memory (lib_src_memory.json)

Each JSON file holds the raw measurements and each *_table.rst file is rendered
from it by tests/utils/usage_tables.py. The measurement tests (test_mrhf.py and
test_fixed_ratio_mips.py in tests/sim_tests, and tests/test_memory_usage.py) fail when
a measurement differs from the JSON by more than a small tolerance.
tests/test_usage_tables.py checks the committed RST matches the committed JSON.

If a change is expected, rebuild and rerun the measurement with --update, which
rewrites the JSON and RST files, then review and commit them. For example, from
tests/sim_tests:

	pytest -n 1 -m prepare test_fixed_ratio_mips.py
	pytest -n auto -m main test_fixed_ratio_mips.py --update
	pytest ../test_memory_usage.py --update

Every measurement run also writes the committed JSON updated with its
measurements, and the tables rendered from it, to a measured/ folder beside the
committed ones (for MIPS, in a subfolder named after the architectures
measured). Jenkins archives these folders. VX4 MIPS can only be measured in
Jenkins: copy the archived measured/vx4b files over the committed ones before
any local --update, because they also hold the XS2/XS3 values Jenkins checked
against.
