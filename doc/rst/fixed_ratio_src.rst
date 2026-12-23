
|newpage|

**********************************
HiFi quality fixed factor of 3 SRC
**********************************

The SRC library includes synchronous sample rate conversion functions to downsample (decimate) and oversample (upsample or interpolate) by a fixed factor of 3.

These components offer a high quality conversion with an SNR of 130 dB.

In each case, the processing is carried out each time a single output sample is required. In the case of the decimator, three input samples are passed to the filter with a resulting one sample output on calling the processing function. The interpolator produces an output sample each time the processing function is called but will require a single sample to be pushed into the filter every third cycle. All samples use Q1.31 format (left justified signed 32b integer).

Both sample rate converters are based on a 144 tap FIR filter with two sets of coefficients available, depending on application requirements:

 * ``firos3_b_144.dat`` / ``firds3_b_144.dat`` - These filters have 20 dB of attenuation at the Nyquist frequency and a higher cutoff frequency
 * ``firos3_144.dat`` / ``firds3_144.dat`` - These filters have 60 dB of attenuation at the Nyquist frequency but trade this off with a lower cutoff frequency

The default setting is to use the coefficients that provide 60 dB of attenuation at the Nyquist frequency.

The filter coefficients may be selected by adjusting the line::

  #define   FIROS3_COEFS_FILE

and::

  #define   FIRDS3_COEFS_FILE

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

******************************
Voice quality fixed ratio SRC
******************************

The voice quality SRC components convert by a fixed factor of 3, between 48 kHz and 16 kHz, or of
3/2, between 48 kHz and 32 kHz or between 24 kHz and 16 kHz. They are declared in ``src_poly.h``:

.. list-table:: Voice quality fixed ratio SRC functions
    :header-rows: 1

    * - Function
      - Ratio
      - Taps
      - Conversion
      - Architectures
    * - ``src_ds_3_72t``
      - 1/3
      - 72
      - 48 kHz to 16 kHz
      - xcore-200 and XS3
    * - ``src_us_3_72t``
      - 3
      - 72
      - 16 kHz to 48 kHz
      - xcore-200 and XS3
    * - ``src_ds_3_96t``
      - 1/3
      - 96
      - 48 kHz to 16 kHz
      - XS3
    * - ``src_us_3_96t``
      - 3
      - 96
      - 16 kHz to 48 kHz
      - XS3
    * - ``src_ds_2_3_96t``
      - 2/3
      - 96
      - 48 kHz to 32 kHz, 24 kHz to 16 kHz
      - XS3
    * - ``src_us_3_2_96t``
      - 3/2
      - 96
      - 32 kHz to 48 kHz, 16 kHz to 24 kHz
      - XS3
    * - ``src_ds_2_3_48t``
      - 2/3
      - 48
      - 48 kHz to 32 kHz, 24 kHz to 16 kHz
      - XS3
    * - ``src_us_3_2_48t``
      - 3/2
      - 48
      - 32 kHz to 48 kHz, 16 kHz to 24 kHz
      - XS3

The 96 and 48 tap functions always use the VPU. ``SRC_USE_VPU`` selects the VPU (the XS3 default) or the
scalar implementation of the 72 tap functions, which are not bit-exact with each other; set it as
described in :ref:`src_configuration`. The low level kernels in ``src_low_level.h`` do not depend on
``SRC_USE_VPU``.

The filters have linear phase. They minimise the stopband energy plus a small weight on the passband
error, within limits on the passband ripple and the stopband level. The weight lowers the average
ripple, for about 1 dB more stopband energy. The stopband starts at the image of the passband edge
about the lower Nyquist frequency, so signals between the two edges alias above the passband.
In the tables below, the passband and stopband edges are fractions of the lower sample rate.

The 96 tap filters have been designed for voice applications and, in particular, conformance to the
`Microsoft Teams` v5 specification.

All input and output samples are signed 32 bit integers and the coefficient tables are Q30. Each
upsampler table includes the upsampling gain, and a custom upsampler table must include it too.
The delay lines must be zeroed before first use.

.. note::
    Outputs saturate to [INT32_MIN, INT32_MAX]. With the VPU, each coefficient-sample product is
    rounded, so outputs can differ from an exactly rounded result by up to half an LSB per tap.
    The scalar implementation rounds the output to nearest (ties up).

.. _voice_vpu_custom_tables:

Custom coefficient tables
=========================

The VPU accumulates each phase in 8 lanes, and lane ``i`` sums taps ``i``, ``i+8``, ``i+16`` and so
on. The absolute values of the coefficients in each lane must sum to less than 1.0 (``1 << 30`` in
Q30), with the gain of the table included. Otherwise a lane can overflow before the output is
saturated, and the output wraps. This applies to all tables used with the VPU, including the 72 tap
tables when ``SRC_USE_VPU`` is set.

``python -m lib_src.voice.generate`` checks this limit for the tables it generates. For other
tables, call ``lib_src.voice.design.check_vpu_table`` with the Q30 table, one row per phase.

Voice resource utilisation
==========================

Each function is called 16000 times per second for one channel. The MHz and thread cycles use the
method described in :ref:`fixed_ratio_mips_measurement`. :numref:`fig_fixed_voice_mhz` shows each
implementation.

.. include:: ../../tests/sim_tests/mips_tables/fixed_voice_mips_table.rst

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`. Each profile covers a downsampler
and upsampler pair.

.. include:: ../../tests/firmware/test_memory_usage/tables/fixed_voice_memory_table.rst

Fixed factor of 3, 72 taps
==========================

The 72 tap filter is in ``coeffs_src_3_72t.h``. For 48 kHz and 16 kHz, its ripple is at most
0.19 dB up to 7 kHz and 0.05 dB up to 6.3 kHz, its gain is -2.95 dB at 7.5 kHz and -10.4 dB at
8 kHz, and its attenuation is at least 69 dB from 9 kHz. The filter specification is shown in
:numref:`src_3_72t_filter`.

.. _src_3_72t_filter:
.. list-table:: Fixed Factor of 3 Voice 72 tap SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_ds_3_72t
      - 0.4375
      - 0.5625
      - ±0.19 dB
      - 69 dB min
      - 72
    * - src_us_3_72t
      - 0.4375
      - 0.5625
      - ±0.19 dB
      - 69 dB min
      - 72

..
  .. doxygenvariable:: coeffs_src_ds_3_72t
  .. doxygenvariable:: coeffs_src_us_3_72t

The downsampler uses the table ``coeffs_src_ds_3_72t`` and the upsampler ``coeffs_src_us_3_72t``.
The coefficient tables and the delay lines must be 8 byte aligned. The filter characteristics are
shown in :numref:`src_3_72t` and :numref:`src_3_72t_pb`.

.. _src_3_72t:
.. figure:: images/src_3_72t.png
   :width: 80%

   Fixed Factor of 3 Voice 72 tap SRC filter response

.. _src_3_72t_pb:
.. figure:: images/src_3_72t_pb.png
  :width: 80%

  Fixed Factor of 3 Voice 72 tap SRC passband ripple

.. doxygengroup:: src_3_72t
   :content-only:

Fixed factor of 3, 96 taps
==========================

The 96 tap filters use fewer cycles than the 72 tap scalar implementation and offer a much improved
filter response. The gain is -1.9 dB at 7.5 kHz and -9.7 dB at 8 kHz. The filter specification is
shown in :numref:`src_3_96t_filter`.

.. _src_3_96t_filter:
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

The fixed factor of 3 components produce three samples for each call passing one sample in the case
of upsampling and produce a single sample for each call passing three samples in the case of
downsampling. The downsampler uses the table ``coeffs_src_ds_3_96t`` and the upsampler
``coeffs_src_us_3_96t``. The filter characteristics are shown in :numref:`src_3_96t` and
:numref:`src_3_96t_pb`.

.. _src_3_96t:
.. figure:: images/src_3_96t.png
   :width: 80%

   Fixed Factor of 3 Voice VPU SRC filter response

.. _src_3_96t_pb:
.. figure:: images/src_3_96t_pb.png
  :width: 80%

  Fixed Factor of 3 Voice VPU SRC passband ripple

.. doxygengroup:: src_3_96t
   :content-only:

Fixed factor of 3/2, 96 taps
============================

The fixed factor of 3/2 VPU sample rate converters use a rational factor polyphase architecture to
achieve the non-integer rate ratio. Downsampling takes two phases while upsampling takes three. The
filter is the 96 tap filter of the fixed factor of 3 SRCs, run at 96 kHz, or 48 kHz for conversion
between 24 kHz and 16 kHz. The filter specification is shown in :numref:`src_3_2_96t_filter`.

.. _src_3_2_96t_filter:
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

The fixed factor of 3/2 components produce three samples for each call passing two samples in the
case of upsampling and produce two samples for each call passing three samples in the case of
downsampling. The downsampler uses the table ``coeffs_src_ds_2_3_96t``, which includes the x2
interpolation gain, and the upsampler ``coeffs_src_us_3_2_96t``. The filter characteristics are
shown in :numref:`src_3_2_96t` and :numref:`src_3_2_96t_pb`.

.. _src_3_2_96t:
.. figure:: images/src_3_2_96t.png
   :width: 80%

   Fixed Factor of 3/2 Voice VPU SRC filter response

.. _src_3_2_96t_pb:
.. figure:: images/src_3_2_96t_pb.png
  :width: 80%

  Fixed Factor of 3/2 Voice VPU SRC passband ripple

.. doxygengroup:: src_3_2_96t
   :content-only:

Fixed factor of 3/2, 48 taps
============================

The 48 tap SRCs use fewer cycles and less memory than the 96 tap SRCs, with a narrower passband. The
filter runs at 96 kHz, or 48 kHz for conversion between 24 kHz and 16 kHz. For 48 kHz and 32 kHz, its
gain is -1.9 dB at 14 kHz and -9.2 dB at 16 kHz. The filter specification is shown in
:numref:`src_3_2_48t_filter`.

.. _src_3_2_48t_filter:
.. list-table:: Fixed Factor of 3/2 Voice 48 tap VPU SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_ds_2_3_48t
      - 0.375
      - 0.625
      - ±0.02 dB
      - 80 dB min
      - 48
    * - src_us_3_2_48t
      - 0.375
      - 0.625
      - ±0.02 dB
      - 80 dB min
      - 48

The downsampler uses the table ``coeffs_src_ds_2_3_48t``, which includes the x2 interpolation gain,
and the upsampler ``coeffs_src_us_3_2_48t``. The filter characteristics are shown in
:numref:`src_3_2_48t` and :numref:`src_3_2_48t_pb`.

.. _src_3_2_48t:
.. figure:: images/src_3_2_48t.png
   :width: 80%

   Fixed Factor of 3/2 Voice 48 tap VPU SRC filter response

.. _src_3_2_48t_pb:
.. figure:: images/src_3_2_48t_pb.png
  :width: 80%

  Fixed Factor of 3/2 Voice 48 tap VPU SRC passband ripple

.. doxygengroup:: src_3_2_48t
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

