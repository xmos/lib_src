The ASRC uses cascaded FIR filters and computes adaptive coefficients for the
final filter. These coefficients are shared between the channels of an ASRC
instance. Consequently, each additional channel generally requires less
processing than the first, because coefficient calculation is not repeated.
For the :ref:`ASRC task <asrc_task_header>`, this is estimated to reduce the
processing requirement by about 10% per additional channel per worker thread.

The tables show the peak estimated MHz per channel averaged over a two-channel
instance; they do not separately measure the first channel or the cost of an
additional channel. For each rate pair, the largest result from ratio deviations
0.990099, 1.000000 and 1.009999 is shown.

Measurements use the simulator, four input samples per block, 256 input samples
per channel and dithering disabled. The estimates use a 100 MHz reference timer,
a 600 MHz processor and five logical cores; values are rounded up to whole MHz.
Scalar results are measured on XS3 and are indicative, not exact VX4 scalar
measurements. Allow additional headroom for buffering and communication.

.. include:: ../../tests/sim_tests/mips_tables/asrc_mips_table.rst
