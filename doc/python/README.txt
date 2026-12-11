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



To run the script:

	python3 doc_asrc.py


By default, this will create a "_build" folder, containing sub-folders:
	./input		all generated test files
	./expected	simulation output from the models
	./output	plots and a csv format log file
	./rst		a single rst file which incorporates all the plots and log file as a table

RESOURCE USAGE DOCUMENTATION
============================

Local documentation builds use the existing MIPS and XS3 memory tables in
``doc/rst`` without requiring measurement reports. Jenkins generates fresh
reports and updates the tables before building the documentation. The voice
SRC reports come from tests/sim_tests/test_voice_mips.py. To update
them locally after generating the reports, run from the repository root:

	python doc/python/generate_mips_usage.py tests/sim_tests doc/rst
	python doc/python/generate_memory_usage.py tests/sim_tests/memory_usage.csv doc/rst

The six MIPS CSV reports can also be downloaded from the matching Jenkins
run's archived artifacts into ``tests/sim_tests`` before running the MIPS
generator. The memory CSV is stashed by Jenkins but not archived; generate it
locally with the XS3 memory test.

After collecting all reports, Jenkins regenerates the tables and checks them
against the committed documentation. Individual measurement runs only produce
reports; they do not check the tables. The MIPS generator requires all six
converter and architecture reports. To run the same check locally after
regenerating the tables, use the command below. On mismatch, it shows the first
20 diff lines:

	python doc/python/check_resource_usage_matches.py

If the generated tables differ from the committed documentation and the
changes are expected, review and commit them from the repository root:

	git diff HEAD -- doc/rst
	git add doc/rst/resource_usage_mips_asrc.rst doc/rst/resource_usage_mips_ssrc.rst doc/rst/multi_rate_hifi_src.rst doc/rst/fixed_ratio_src.rst doc/rst/asynchronous_fifo/asynchronous_fifo.rst doc/rst/asrc_task/asrc_task.rst
	git diff --cached
	git commit -m "Update resource usage documentation"
