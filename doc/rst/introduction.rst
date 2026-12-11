
************
Introduction
************

lib_src components
==================

``lib_src`` provides both synchronous and asynchronous audio sample rate conversion functions.

``lib_src`` includes the following components:

  * HiFi quality multi-rate sample rate conversion:

    * Synchronous Sample Rate Converter (SSRC) function
    * Asynchronous Sample Rate Converter (ASRC) function

    Both are accelerated by the Vector Processing Unit (VPU) on VPU-equipped xcore devices.

  * HiFi quality fixed factor sample rate conversion:

    * Synchronous factor of 3 downsample function (``src_ds3``)
    * Synchronous factor of 3 oversample function (``src_os3``)

  * Voice quality fixed factor sample rate conversion:

    * Synchronous factor of 3 downsample function (``src_ds3_voice``)
    * Synchronous factor of 3 oversample function (``src_us3_voice``)

  * Voice quality fixed factor sample rate conversion optimised for XS3:

    * Synchronous factor of 3 downsample function (``src_ff3_96t_ds``)
    * Synchronous factor of 3 oversample function (``src_ff3_96t_us``)
    * Synchronous factor of 3/2 downsample function (``src_rat_2_3_96t_ds``)
    * Synchronous factor of 3/2 oversample function (``src_rat_3_2_96t_us``)

  * Integration support:

    * Asynchronous FIFO with controller for use with ASRC
    * ASRC task which combines the Asynchronous FIFO and the ASRC function to porovide a re-usable ASRC solution
      for applications.

The component listing above includes three different component options that support fixed factor of
3 up/downsampling. To order to choose which one to use follow these steps:

  #. If HiFi quality (130 dB SNR) up/downsampling is required, use ``src_ds3`` or ``src_os3``.
  #. If voice quality (65 dB SNR) is required on xcore-200, use ``src_ds3_voice`` or ``src_us3_voice``.
  #. If voice quality (75 dB SNR) is required on VPU-equipped XS3 devices, use ``src_ff3_96t_ds`` or ``src_ff3_96t_us``.

API support by architecture
===========================

For filter APIs, the columns indicate which execution modes the filter
implements. The asynchronous FIFO and ASRC task are available on all
architectures.

.. list-table::
   :header-rows: 1
   :stub-columns: 1
   :widths: 40 15 15 15 15

   * - API
     - XS2/XS3 scalar
     - XS3 VPU
     - VX4B scalar
     - VX4B VPU
   * - ASRC
     - Yes
     - Yes
     - Yes
     - Yes
   * - SSRC
     - Yes
     - Yes
     - Yes
     - Yes
   * - ``src_ds3``
     - Yes
     - No
     - No
     - No
   * - ``src_os3``
     - Yes
     - No
     - No
     - No
   * - ``src_ds3_voice``
     - Yes
     - No
     - No
     - No
   * - ``src_us3_voice``
     - Yes
     - No
     - No
     - No
   * - ``src_ff3_96t_ds``
     - No
     - Yes
     - No
     - No
   * - ``src_ff3_96t_us``
     - No
     - Yes
     - No
     - No
   * - ``src_rat_2_3_96t_ds``
     - No
     - Yes
     - No
     - No
   * - ``src_rat_3_2_96t_us``
     - No
     - Yes
     - No
     - No
   * - Asynchronous FIFO
     - Yes
     - Yes
     - Yes
     - Yes
   * - ASRC task
     - Yes
     - Yes
     - Yes
     - Yes

Using lib_src
=============

``lib_src`` is intended to be used with the `XCommon CMake <https://www.xmos.com/file/xcommon-cmake-documentation/?version=latest>`_
, the `XMOS` application build and dependency management system.

To use this library, include ``lib_src`` in the application's ``APP_DEPENDENT_MODULES`` list, for example::

    set(APP_DEPENDENT_MODULES "lib_src")

Applications should then include the ``src.h`` header file.

.. _src_output_level:

Output level and headroom
-------------------------

A full-scale digital signal can have peaks between its samples that exceed full scale. For example,
the sequence ``1, 1, -1, -1`` is a sine at a quarter of the sample rate with a peak of +3 dB FS.
Resampling reconstructs these peaks, which would saturate the filters.

``lib_src`` therefore provides two sets of filter coefficients, selected at compile time:

* **Headroom (default)**: each conversion attenuates the signal by 3.1 dB,
  so full-scale sinusoidal inputs do not saturate.
  A filter whose peak passband gain is above 0 dB is attenuated further by that peak: the
  ``src_ds3_voice`` and ``src_us3_voice`` filter has 0.64 dB of passband ripple, so it attenuates by 3.74 dB.
  Cascaded conversions, such as a fixed factor of 3 upsample followed by a downsample, each apply
  the attenuation.
* **Absolute level**: the output level equals the input level, but full-scale inputs with
  intersample peaks saturate. Select these coefficients with the ``LIB_SRC_COEFS``
  CMake variable in the application's ``CMakeLists.txt``, before ``XMOS_REGISTER_APP()``::

    set(LIB_SRC_COEFS ABSOLUTE)

  or on the command line with ``-DLIB_SRC_COEFS=ABSOLUTE``. Valid values are ``HEADROOM`` (the
  default) and ``ABSOLUTE``; any other value stops the build. The variable defines
  ``SRC_COEFS_ABSOLUTE_LEVEL`` for the whole application, and only the selected set is linked.

.. note::

    Inputting non-sinusoidal 0 dB FS signals into filters with saturation support (including ASRC and SSRC)
    can potentially cause clipping in the filter banks due to the `Gibbs phenomenon <https://en.wikipedia.org/wiki/Gibbs_phenomenon>`_,
    including an abrupt start of a full-scale signal. The default headroom covers sinusoidal signals;
    attenuate the input further if such signals must not clip.
