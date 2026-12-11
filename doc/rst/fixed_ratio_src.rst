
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

The OS3 processing takes up to 153 core cycles to compute a sample which translates to 1.53 :math:`{\mu}s` at 100 MHz or 2.448 :math:`{\mu}s` at 62.5 MHz core speed. This permits up to 8 channels of 16 kHz -> 48 kHz sample rate conversion in a single 62.5MHz core.

The DS3 processing takes up to 389 core cycles to compute a sample which translates to 3.89 :math:`{\mu}s` at 100 MHz or 6.224 :math:`{\mu}s` at 62.5 MHz core speed. This permits up to 9 channels of 48 kHz -> 16 kHz sample rate conversion in a single 62.5MHz core.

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
  If voice quality (65 dB SNR) is required on xcore-200, use ds3_voice or us3_voice.
  If voice quality (75 dB SNR) is required on VPU-equipped XS3 devices, use ff3_96t_ds or ff3_96t_us.

HiFi memory utilisation
=======================

For the XS3 measurement method, see :ref:`xs3_memory_measurement`.

.. BEGIN GENERATED MEMORY FIXED HIFI

.. list-table:: Incremental XS3 memory usage by API profile (bytes)
   :header-rows: 1
   :width: 100%
   :widths: 40 15 15 15 15

   * - API profile
     - Code
     - Stack
     - Library data
     - Total
   * - Fixed-factor-of-3 downsampler
     - 920
     - 64
     - 576
     - 1560
   * - Fixed-factor-of-3 upsampler
     - 908
     - 64
     - 580
     - 1552

.. END GENERATED MEMORY FIXED HIFI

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
that are suitable for voice applications. They provide voice quality SNR (around 60 dB) and use a
72 tap Remez FIR filter and are optimized for the XS2 instruction set.

.. warning::
    These SRC components have been deprecated. For new designs targeting VPU-equipped XS3 devices,
    use the XS3-optimised components, which provide better voice quality and use approximately half
    the MIPS. See `ff3_voice_vpu_hdr`_.

.. _ff3v_resource_utilisation:

Voice resource utilisation
==========================

The tables show the MHz per channel and the thread cycles per call of each voice function.
A thread cycle is one instruction issue slot of a logical core. MHz per channel is the thread
cycles per 16 kHz sample multiplied by 16 kHz, rounded up to 0.01 MHz; cycle counts are rounded
to the nearest whole cycle. With up to five active logical cores, each logical core runs at
100 MHz on a 500 MHz xcore-200 device and at 120 MHz on a 600 MHz XS3 device.

Measurements use the simulator, XTC Tools 15.3.1 and ``-O3``, and time 1000 calls of each
function. The counts include the call and argument setup and do not depend on the sample values.

.. BEGIN GENERATED MIPS FIXED VOICE

.. _fig_ff3v_mhz:

.. list-table:: Voice SRC usage per channel (MHz): Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 27 27

   * - Conversion
     - xcore-200
     - XS3
   * - 48 kHz to 16 kHz (``src_ds3_voice``)
     - 4.24
     - 4.18
   * - 16 kHz to 48 kHz (``src_us3_voice``)
     - 3.91
     - 3.91

.. list-table:: Voice SRC thread cycles per call: Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 18 18 18

   * - Function
     - Calls per 16 kHz sample
     - xcore-200
     - XS3
   * - ``src_ds3_voice_add_sample``
     - 2
     - 85
     - 83
   * - ``src_ds3_voice_add_final_sample``
     - 1
     - 95
     - 95
   * - ``src_us3_voice_input_sample``
     - 1
     - 92
     - 92
   * - ``src_us3_voice_get_next_sample``
     - 2
     - 76
     - 76

.. END GENERATED MIPS FIXED VOICE

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`.

.. BEGIN GENERATED MEMORY FIXED VOICE

.. list-table:: Incremental XS3 memory usage by API profile (bytes)
   :header-rows: 1
   :width: 100%
   :widths: 40 15 15 15 15

   * - API profile
     - Code
     - Stack
     - Library data
     - Total
   * - Fixed-factor voice API (scalar)
     - 784
     - 40
     - 300
     - 1124

.. END GENERATED MEMORY FIXED VOICE

..
  .. doxygenvariable:: src_ff3v_fir_coefs

The downsampler and upsampler share the Q30 table ``src_ff3v_fir_coefs``. The downsampler output
is the accumulator and the upsampler output is 3 times the accumulator, which gives the upsampling
gain. Each output is rounded to nearest (ties up) and saturated to 32 bits.

Voice quality DS3 API
=====================

.. doxygenfunction:: src_ds3_voice_add_sample

.. doxygenfunction:: src_ds3_voice_add_final_sample

Voice quality US3 API
=====================

.. doxygenfunction:: src_us3_voice_input_sample

.. doxygenfunction:: src_us3_voice_get_next_sample

*************************************************************
Voice quality fixed factor of 3 and 3/2 SRC optimised for XS3
*************************************************************

A set of SRC components are provided which are optimised for the Vector Processing Unit (VPU) and
are suitable for voice applications. They cannot be run on XS2 based devices.

The fixed factor of 3 SRC components are designed for conversion between 48 kHz to 16 kHz and the
fixed factor of 3/2 are designed for conversion between 48 kHz and 32 kHz.

They have been designed for voice applications and, in particular, conformance to the `Microsoft
Teams` v5 specification.

.. warning::
    Synchronous fixed factor of 3 and 3/2 downsample and oversample functions for voice applications
    optimised for the XS3 Vector Processing Unit currently overflow rather than saturate in cases
    where a full scale input causes a perturbation above full scale at the output.
    To avoid this scenario, ensure that the input amplitude is always 3.5 dB below full scale.

.. _ff3_vpu_resource_utilisation:

VPU resource utilisation
========================

Each function is called 16000 times per second for one channel. The MHz and thread cycles use the
method described in :ref:`ff3v_resource_utilisation`.

.. BEGIN GENERATED MIPS FIXED VPU

.. _fig_ff3_vpu_mhz:

.. list-table:: Voice SRC usage per channel (MHz): XS3 VPU
   :header-rows: 1
   :width: 100%
   :widths: 34 30 18 18

   * - Function
     - Conversion
     - Thread cycles per call
     - MHz
   * - ``src_ff3_96t_ds``
     - 48 kHz to 16 kHz
     - 147
     - 2.36
   * - ``src_ff3_96t_us``
     - 16 kHz to 48 kHz
     - 130
     - 2.08
   * - ``src_rat_2_3_96t_ds``
     - 48 kHz to 32 kHz
     - 155
     - 2.48
   * - ``src_rat_3_2_96t_us``
     - 32 kHz to 48 kHz
     - 145
     - 2.32

.. END GENERATED MIPS FIXED VPU

The following XS3 memory measurements use the configuration and method
described in :ref:`xs3_memory_measurement`. The profile covers the fixed factor
of 3 and 3/2 VPU APIs together.

.. BEGIN GENERATED MEMORY FIXED VPU

.. list-table:: Incremental XS3 memory usage by API profile (bytes)
   :header-rows: 1
   :width: 100%
   :widths: 40 15 15 15 15

   * - API profile
     - Code
     - Stack
     - Library data
     - Total
   * - Fixed-factor VPU polyphase API
     - 1616
     - 96
     - 1160
     - 2872

.. END GENERATED MEMORY FIXED VPU

.. _ff3_voice_vpu_hdr:

Fixed factor of 3 VPU implementation
====================================

The filters use about half of the cycles of the previous fixed factor of 3 functions but at
the same time offer a much improved filter response thanks to an increased filter length of 96 taps
(compared with 72 taps) and use of a Kaiser window with a beta of 4.0.
The filter specification is shown in :numref:`src_ff3_vpu_filter` and the MHz usage in
:numref:`fig_ff3_vpu_mhz`.

.. _src_ff3_vpu_filter:
.. list-table:: Fixed Factor of 3 Voice VPU SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_ff3_96t_ds
      - 0.475
      - 0.525
      - 0.01 dB
      - 70 dB min
      - 96
    * - src_ff3_96t_us
      - 0.475
      - 0.525
      - 0.01 dB
      - 70 dB min
      - 96

The fixed factor of 3 components produce three samples for each call passing one sample in the case of upsampling and produce a single sample for each call passing three samples in the case of downsampling.
All input and output samples are signed 32 bit integers. The filter characteristics are shown in :numref:`src_ff3_vpu` and :numref:`src_ff3_vpu_pb`.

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

.. doxygengroup:: src_ff3_96t_ds
   :content-only:

Voice quality US3 VPU API
=========================

.. doxygengroup:: src_ff3_96t_us
   :content-only:

Fixed factor of 3/2 VPU implementation
======================================

The fixed factor of 3/2 VPU sample rate converts use a rational factor polyphase architecture to achieve the non-integer rate ratio. Downsampling takes two phases while upsampling takes three. The filters have been designed with a Kaiser window with a beta of 3.2. The filter specification is shown in :numref:`src_ff3_2_vpu_filter` and the MHz usage in :numref:`fig_ff3_vpu_mhz`.

.. _src_ff3_2_vpu_filter:
.. list-table:: Fixed Factor of 3/2 Voice VPU SRC characteristics
    :header-rows: 1

    * - Filter
      - Passband
      - Stopband
      - Ripple
      - Attenuation
      - Taps
    * - src_rat_2_3_96t_ds
      - 0.46875
      - 0.53125
      - 0.03 dB
      - 70 dB
      - 96
    * - src_rat_3_2_96t_us
      - 0.46875
      - 0.53125
      - 0.03 dB
      - 70 dB
      - 96

The fixed factor of 3/2 components produce three samples for each call passing two samples in the case of upsampling and produce two samples for each call passing three samples in the case of downsampling.
All input and output samples are signed 32 bit integers. The filter characteristics are shown in :numref:`src_ff3_2_vpu` and :numref:`src_ff3_2_vpu_pb`.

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

.. doxygengroup:: src_rat_2_3_96t_ds
   :content-only:

Voice quality US3/2 API
=======================

.. doxygengroup:: src_rat_3_2_96t_us
   :content-only:

