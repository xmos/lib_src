.. _xs3_memory_measurement:

XS3 memory measurement
======================

The memory tables in the component sections give the incremental XS3 (xcore.ai) memory
required when each API profile is compiled and linked into a minimal
application. Memory usage for other architectures will be similar. Values shown are differences
(additional memory) from a matching baseline application built with XTC Tools 15.3.1, ``-Os`` and target
``XK-EVK-XU316``. The multi-rate converter profiles use two channels and four input
samples per call; the standalone FIFO uses two channels and a depth of 16. The
ASRC task uses two channels, one worker thread, four input samples per call and
a FIFO depth of 50. Rows group related API entry points, such as a converter's
init/process pair; the FIFO profile includes ASRC timestamp interpolation.

Measurements use the dependency versions declared in ``lib_src/lib_build_info.cmake``.
Existing sandbox checkouts can override those versions, so check the build's
``manifest.txt`` and ensure the dependencies are clean and at the declared releases
when reproducing the tables.

Code is linked program code, stack is the compiler-calculated stack requirement,
and library data is linked static data and BSS, including library coefficient
tables. Total is the sum of those three columns. The measurements exclude the
test application's state and sample buffers: each baseline retains the same
application-owned storage as its API profile. Stack and data used internally by
the library, including the ASRC task's internal state, remain included.

.. note::

   The reported memory does not include application-owned buffers or state,
   such as sample buffers and FIFO storage. Budget for these separately.

Each measurement also includes the small amount of caller code and stack needed
to exercise its API, and can be affected by linker alignment. A shared stack
probe in each profile and baseline keeps the measured call path above the
runtime startup stack minimum; its own storage is subtracted. These are example
configurations, not fixed costs for every application. Applications must also
budget separately for their other code.

