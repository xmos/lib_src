The SSRC uses cascaded FIR filters, including a polyphase filter for conversions
between the 44.1 kHz and 48 kHz rate families. The tables show peak estimated
MHz per channel for a two-channel instance.

Measurements use the simulator, four input samples per block, 256 input samples
per channel and dithering disabled. The estimates use a 100 MHz reference timer,
a 600 MHz processor and five logical cores; values are rounded up to whole MHz.
Scalar results are measured on XS3 and are indicative, not exact VX4 scalar
measurements. Allow additional headroom for buffering and communication.

.. include:: ../../tests/sim_tests/mips_tables/ssrc_mips_table.rst
