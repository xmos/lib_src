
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

  * Voice quality fixed ratio sample rate conversion:

    * Synchronous factor of 3 downsample function (``src_ds_3_72t``)
    * Synchronous factor of 3 oversample function (``src_us_3_72t``)
    * Synchronous factor of 3 downsample function (``src_ds_3_96t``)
    * Synchronous factor of 3 oversample function (``src_us_3_96t``)
    * Synchronous factor of 3/2 downsample function (``src_ds_2_3_96t``)
    * Synchronous factor of 3/2 oversample function (``src_us_3_2_96t``)
    * Synchronous factor of 3/2 downsample function (``src_ds_2_3_48t``)
    * Synchronous factor of 3/2 oversample function (``src_us_3_2_48t``)

  * Integration support:

    * Asynchronous FIFO with controller for use with ASRC
    * ASRC task which combines the Asynchronous FIFO and the ASRC function to porovide a re-usable ASRC solution
      for applications.

The component listing above includes three different component options that support fixed factor of
3 up/downsampling. To order to choose which one to use follow these steps:

  #. If HiFi quality (130 dB SNR) up/downsampling is required, use ``src_ds3`` or ``src_os3``.
  #. If voice quality (69 dB attenuation) is required on xcore-200, use ``src_ds_3_72t`` or ``src_us_3_72t``.
  #. If voice quality (85 dB attenuation) is required on VPU-equipped XS3 devices, use ``src_ds_3_96t`` or ``src_us_3_96t``.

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
   * - ``src_ds_3_72t``
     - Yes
     - Yes
     - No
     - No
   * - ``src_us_3_72t``
     - Yes
     - Yes
     - No
     - No
   * - ``src_ds_3_96t``
     - No
     - Yes
     - No
     - No
   * - ``src_us_3_96t``
     - No
     - Yes
     - No
     - No
   * - ``src_ds_2_3_96t``
     - No
     - Yes
     - No
     - No
   * - ``src_us_3_2_96t``
     - No
     - Yes
     - No
     - No
   * - ``src_ds_2_3_48t``
     - No
     - Yes
     - No
     - No
   * - ``src_us_3_2_48t``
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

.. note::

    Inputting non-sinusoidal 0 dB FS signals into filters with saturation support (including ASRC and SSRC)
    can potentially cause clipping in the filter banks due to the `Gibbs phenomenon <https://en.wikipedia.org/wiki/Gibbs_phenomenon>`_.
    It is recommended to keep the input signal below -1 dB FS (about 10% headroom) to avoid potential clipping.

.. _src_configuration:

Library configuration
=====================

``lib_src`` build-time settings have defaults in ``src_conf_default.h``. An application can
override them either with compiler flags in its ``CMakeLists.txt``, for example:

.. code-block:: cmake

    set(APP_COMPILER_FLAGS -DSRC_USE_VPU=0)

or, following the XMOS library convention, by providing an optional ``src_conf.h`` file in one of
the application's include directories (``APP_INCLUDES``, ``src`` by default). The build system
detects this header and ``lib_src`` includes it, so the settings apply to the library and the
application alike:

.. code-block:: c

    #pragma once

    #define SRC_USE_VPU 0

The available settings are:

.. doxygendefine:: SRC_USE_VPU
