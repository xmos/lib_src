
|newpage|

**********************************
HiFi quality fixed factor of 3 SRC
**********************************

The SRC library includes synchronous sample rate conversion functions to downsample (decimate) and oversample (upsample or interpolate) by a fixed factor of 3.

These components offer a high quality conversion with an SNR of 130 dB.

In each case, the processing is carried out each time a single output sample is required. In the case of the decimator, three input samples are passed to the filter with a resulting one sample output on calling the processing function. The interpolator produces an output sample each time the processing function is called but will require a single sample to be pushed into the filter every third cycle. All samples use Q1.31 format (left justified signed 32b integer).

Both sample rate converters are based on a 144 tap FIR filter with two sets of coefficients available, depending on application requirements:

 * ``coeffs_src_us_3_144t_b`` / ``coeffs_src_ds_3_144t_b`` - These filters have more than 60 dB of attenuation at the Nyquist frequency of the lower sample rate but trade this off with a lower cutoff frequency
 * ``coeffs_src_us_3_144t`` / ``coeffs_src_ds_3_144t`` - These filters have about 20 dB of attenuation at the Nyquist frequency of the lower sample rate and a higher cutoff frequency

By default the downsampler uses ``coeffs_src_ds_3_144t_b`` and the upsampler uses ``coeffs_src_us_3_144t``.

The tables are Q30 (Q2.30). ``python -m lib_src.coefs`` generates them, with the filter specs of the
ScopeFIR ``.sfp`` files. Outputs are rounded to nearest and saturated.

The filter coefficients may be selected by adjusting the line::

  #define SRC_FF3_OS3_COEFFS

and::

  #define SRC_FF3_DS3_COEFFS

in the files ``src_ff3_os3.h`` (API for oversampling) and ``src_ff3_ds3.h`` (API for downsampling) respectively.

The processing cost of each converter is shown in :numref:`fig_fixed_hifi_mhz`.

Both downsample and oversample functions return ``ERROR`` or  ``NO_ERROR`` status codes as defined in the return code enums listed below. The only way these functions can error is if the passed `delay_base` structure member is uninitialized (NULL).

The downsampling functions return the following error codes ::

  FIRDS3_NO_ERROR
  FIRDS3_ERROR

The upsampling functions return the following error codes ::

  FIROS3_NO_ERROR
  FIROS3_ERROR

.. tip::
  There are three different component options that support fixed factor of 3 up/downsampling. To help choose which one to use follow these steps:
  If HiFi quality (130 dB SNR) up/downsampling is required, use ds3 or os3.
  If voice quality (69 dB attenuation) is required on xcore-200, use src_ds_3_72t or src_us_3_72t.
  If voice quality (85 dB attenuation) is required on VPU-equipped XS3 devices, use src_ds_3_96t or src_us_3_96t.

HiFi resource utilisation
=========================

The MHz and thread cycles use the method described in :ref:`fixed_ratio_mips_measurement`.
``src_os3_proc`` is timed together with ``src_os3_input`` because its cost depends on the
delay line alignment, which ``src_os3_input`` advances.

.. include:: ../../tests/sim_tests/mips_tables/fixed_hifi_mips_table.rst

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`.

.. include:: ../../tests/firmware/test_memory_usage/tables/fixed_hifi_memory_table.rst

Shared API items
================

.. doxygenenum:: src_ff3_return_code_t

HiFi quality DS3 API
====================

.. doxygenstruct:: src_ds3_ctrl_t

.. doxygenfunction:: src_ds3_init

.. doxygenfunction:: src_ds3_sync

.. doxygenfunction:: src_ds3_proc

HiFi quality OS3 API
====================

.. doxygenstruct:: src_os3_ctrl_t

.. doxygenfunction:: src_os3_init

.. doxygenfunction:: src_os3_sync

.. doxygenfunction:: src_os3_input

.. doxygenfunction:: src_os3_proc

.. include:: ff3_example.rst

***********************************
Voice quality fixed factor of 3 SRC
***********************************

A pair of SRC components supporting upconversion and downconversion by a factor of 3 are provided
that are suitable for voice applications. They use a 72 tap FIR filter, in ``coeffs_src_3_72t.h``.
For 48 kHz and 16 kHz, its ripple is at most 0.19 dB up to 7 kHz and 0.05 dB up to 6.3 kHz, its
gain is -2.95 dB at 7.5 kHz and -10.4 dB at 8 kHz, and its attenuation is at least 69 dB from 9 kHz.

``src_ds_3_72t`` and ``src_us_3_72t`` run on xcore-200 and XS3. ``SRC_USE_VPU`` selects the
VPU (the XS3 default) or the scalar implementation, which are not bit-exact with each other. The
low level kernels in ``src_low_level.h`` do not depend on ``SRC_USE_VPU``.

.. warning::
    These SRC components have been deprecated. For new designs targeting VPU-equipped XS3 devices,
    use the XS3-optimised components, which provide better voice quality and use approximately half
    the MIPS. See `ff3_voice_vpu_hdr`_.

Voice resource utilisation
==========================

The MHz and thread cycles use the method described in :ref:`fixed_ratio_mips_measurement`, for
the scalar implementation. The VPU implementation is in :numref:`fig_fixed_vpu_mhz`.

.. include:: ../../tests/sim_tests/mips_tables/fixed_voice_mips_table.rst

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`.

.. include:: ../../tests/firmware/test_memory_usage/tables/fixed_voice_memory_table.rst

..
  .. doxygenvariable:: coeffs_src_ds_3_72t
  .. doxygenvariable:: coeffs_src_us_3_72t

The downsampler uses the Q30 table ``coeffs_src_ds_3_72t`` and the upsampler
``coeffs_src_us_3_72t``, which includes the x3 upsampling gain. A custom upsampler table must
include it too. Each output is saturated to 32 bits; the scalar implementation first rounds it to
nearest (ties up). The coefficient tables and the delay lines must be 8 byte aligned, and the delay
lines must be zeroed before first use. Custom tables for the VPU implementation must also meet the
limit in :ref:`voice_vpu_custom_tables`.

Voice quality DS3 API
=====================

.. doxygengroup:: src_ds_3_72t
   :content-only:

Voice quality US3 API
=====================

.. doxygengroup:: src_us_3_72t
   :content-only:

*************************************************************
Voice quality fixed factor of 3 and 3/2 SRC optimised for XS3
*************************************************************

A set of SRC components are provided which are optimised for the Vector Processing Unit (VPU) and
are suitable for voice applications. They are only available on XS3, where they always use the VPU.

The fixed factor of 3 SRC components are designed for conversion between 48 kHz to 16 kHz and the
fixed factor of 3/2 are designed for conversion between 48 kHz and 32 kHz, and also suit conversion
between 24 kHz and 16 kHz.

The filters have linear phase. They minimise the stopband energy plus a small weight on the passband
error, within limits on the passband ripple and the stopband level. The weight lowers the average
ripple, for about 1 dB more stopband energy. The stopband starts at the image of the passband edge
about the lower Nyquist frequency, so signals between the two edges alias above the passband.
In the tables below, the passband and stopband edges are fractions of the lower sample rate.

They have been designed for voice applications and, in particular, conformance to the `Microsoft
Teams` v5 specification.

.. note::
    Outputs saturate to [INT32_MIN, INT32_MAX]. Each coefficient-sample product is rounded, so
    outputs can differ from an exactly rounded result by up to half an LSB per tap.

.. _voice_vpu_custom_tables:

Custom coefficient tables
=========================

The VPU accumulates each phase in 8 lanes, and lane ``i`` sums taps ``i``, ``i+8``, ``i+16`` and so
on. The absolute values of the coefficients in each lane must sum to less than 1.0 (``1 << 30`` in
Q30), with the gain of the table included. Otherwise a lane can overflow before the output is
saturated, and the output wraps.

Make custom tables with ``tables_3`` or ``tables_2_3`` of the ``lib_src.design`` Python module. They
take the taps of a prototype filter with unity DC gain, add the gain, and raise an error if a table is
over this limit::

  from lib_src import design

  coeffs_ds, coeffs_us = design.tables_3(taps)

``tables_3_hifi`` does the same for ``src_ds3`` and ``src_os3``, with the limit of their 64-bit
accumulator. For tables made in another way, call ``check_vpu_table`` with the Q30 table, one row per
phase.

VPU resource utilisation
========================

Each function is called 16000 times per second for one channel. The MHz and thread cycles use the
method described in :ref:`fixed_ratio_mips_measurement`.

.. include:: ../../tests/sim_tests/mips_tables/fixed_vpu_mips_table.rst

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`. The profile covers the fixed factor
of 3 and 3/2 VPU APIs together.

.. include:: ../../tests/firmware/test_memory_usage/tables/fixed_vpu_memory_table.rst

.. _ff3_voice_vpu_hdr:

Fixed factor of 3 VPU implementation
====================================

The filters use about half of the cycles of the previous fixed factor of 3 functions but at
the same time offer a much improved filter response thanks to an increased filter length of 96 taps
(compared with 72 taps). The gain is -1.9 dB at 7.5 kHz and -9.7 dB at 8 kHz.
The filter specification is shown in :numref:`src_ff3_vpu_filter` and the MHz usage in
:numref:`fig_fixed_vpu_mhz`.

.. _src_ff3_vpu_filter:
.. list-table:: Fixed Factor of 3 Voice VPU SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_ds_3_96t
      - 0.4375
      - 0.5625
      - ±0.02 dB
      - 85 dB min
      - 96
    * - src_us_3_96t
      - 0.4375
      - 0.5625
      - ±0.02 dB
      - 85 dB min
      - 96

The fixed factor of 3 components produce three samples for each call passing one sample in the case of upsampling and produce a single sample for each call passing three samples in the case of downsampling.
All input and output samples are signed 32 bit integers. The downsampler uses the Q30 table ``coeffs_src_ds_3_96t`` and the upsampler ``coeffs_src_us_3_96t``, which includes the x3 upsampling gain.
The filter characteristics are shown in :numref:`src_ff3_vpu` and :numref:`src_ff3_vpu_pb`.

.. _src_ff3_vpu:
.. figure:: images/src_ff3_vpu.png
   :width: 80%

   Fixed Factor of 3 Voice VPU SRC filter response

.. _src_ff3_vpu_pb:
.. figure:: images/src_ff3_vpu_pb.png
  :width: 80%

  Fixed Factor of 3 Voice VPU SRC passband ripple

Voice quality DS3 VPU API
=========================

.. doxygengroup:: src_ds_3_96t
   :content-only:

Voice quality US3 VPU API
=========================

.. doxygengroup:: src_us_3_96t
   :content-only:

Fixed factor of 3/2 VPU implementation
======================================

The fixed factor of 3/2 VPU sample rate converts use a rational factor polyphase architecture to achieve the non-integer rate ratio. Downsampling takes two phases while upsampling takes three. The filter is the 96 tap filter of the fixed factor of 3 SRCs, run at 96 kHz, or 48 kHz for conversion between 24 kHz and 16 kHz. The filter specification is shown in :numref:`src_ff3_2_vpu_filter` and the MHz usage in :numref:`fig_fixed_vpu_mhz`.

.. _src_ff3_2_vpu_filter:
.. list-table:: Fixed Factor of 3/2 Voice VPU SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_ds_2_3_96t
      - 0.4375
      - 0.5625
      - ±0.02 dB
      - 85 dB min
      - 96
    * - src_us_3_2_96t
      - 0.4375
      - 0.5625
      - ±0.02 dB
      - 85 dB min
      - 96

The fixed factor of 3/2 components produce three samples for each call passing two samples in the case of upsampling and produce two samples for each call passing three samples in the case of downsampling.
All input and output samples are signed 32 bit integers. The downsampler uses the Q30 table ``coeffs_src_ds_2_3_96t`` and the upsampler ``coeffs_src_us_3_2_96t``.
The filter characteristics are shown in :numref:`src_ff3_2_vpu` and :numref:`src_ff3_2_vpu_pb`.

.. _src_ff3_2_vpu:
.. figure:: images/src_rat_vpu.png
   :width: 80%

   Fixed Factor of 3/2 Voice VPU SRC filter response

.. _src_ff3_2_vpu_pb:
.. figure:: images/src_rat_vpu_pb.png
  :width: 80%

  Fixed Factor of 3/2 Voice VPU SRC passband ripple

Voice quality DS3/2 API
=======================

.. doxygengroup:: src_ds_2_3_96t
   :content-only:

Voice quality US3/2 API
=======================

.. doxygengroup:: src_us_3_2_96t
   :content-only:

.. _fixed_ratio_mips_measurement:

*********************************
Fixed ratio SRC MIPS measurement
*********************************

The MIPS tables in the fixed ratio SRC sections show the MHz per channel and the thread cycles
of each fixed ratio SRC function. A thread cycle is one instruction issue slot of a logical core.
MHz per channel is the thread cycles per 16 kHz frame (one 16 kHz or two 32 kHz samples, or
three 48 kHz samples) multiplied by 16 kHz, rounded up to 0.01 MHz; cycle counts are rounded to
the nearest whole cycle. With up to five active logical cores, each logical core runs at 100 MHz
on a 500 MHz xcore-200 device and at 120 MHz on a 600 MHz XS3 device.

Measurements use the simulator, XTC Tools 15.3.1 and ``-O3``, and time 1000 calls of each
function. The counts include the call and argument setup and do not depend on the sample values.

