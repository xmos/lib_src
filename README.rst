:orphan:

###############################
lib_src: Sample rate conversion
###############################

:vendor: XMOS
:version: 2.7.1
:scope: General Use
:description: SSRC/ASRC for xcore
:category: Audio
:keywords: SRC, DSP
:devices: xcore.ai, xcore-200

*******
Summary
*******

The XMOS Sample Rate Conversion (SRC) library provides both synchronous and asynchronous audio
sample rate conversion functions for use on `xcore` devices.

In systems where the rate change is exactly equal to the ratio of nominal rates, synchronous sample rate conversion (SSRC) provides efficient and high performance rate conversion. Where the input and output rates are not locked by a common clock or clocked by an exact rational frequency ratio, the Asynchronous Sample Rate Converter (ASRC) provides a way of streaming high quality audio between the two different clock domains, at the cost of higher processing resource usage. ASRC can ease interfacing in cases where there are multiple digital audio inputs or allow cost saving by removing the need for physical clock recovery using a PLL.

********
Features
********

* Multi-rate Hi-Fi functionality:
   * Synchronous Sample Rate Converter function (SSRC)
   * Asynchronous Sample Rate Converter function (ASRC)
   * Conversion between 44.1, 48, 88.2, 96, 176.4 and 192 KHz input and output sample rates.
   * 32 bit PCM input and output data in Q1.31 signed format.
   * Optional output dithering to 24 bit using Triangular Probability Density Function (TPDF).
   * Optimized for `xcore-200` instruction set with dual-issue and for the Vector Processing Unit for `xcore.ai`.
   * Block based processing - Minimum 4 samples input per call, must be power of 2.
   * Up to 10000 ppm sample rate ratio deviation from nominal rate (ASRC only).
   * Very high quality - SNR greater than 135 dB (ASRC) or 140 dB (SSRC), with THD of less than 0.0001% (reference 1KHz).
   * Configurable number of audio channels per SRC instance.
   * Reentrant library permitting multiple instances with differing configurations and channel count.
   * No external components (PLL or memory) required.
* Fixed factor functionality:
   * Synchronous fixed factor of 3 downsample and oversample functions supporting either HiFi quality or reduced resource requirements for voice applications.
   * Synchronous fixed factor of 3 and 3/2 downsample and oversample functions for voice applications optimised for the XS3 Vector Processing Unit.
* Asynchronous FIFO:
   * Non-blocking thread-safe FIFO for use with ASRC systems.
   * Built in phase detector and control loop to determine the ASRC conversion ratio
   * Enables practical audio systems to be constructed using multiple clock domains and sample rates
* Helper function "ASRC Task":
   * Wraps up the core ASRC function, Asynchronous FIFO and sample change and initialisation logic
   * Provides a simple-to-use and generic ASRC conversion design block suitable for integration into practical systems

************
Known issues
************

* Synchronous fixed factor of 3 and 3/2 downsample and oversample functions for voice applications
    optimised for the XS3 Vector Processing Unit currently overflow rather than saturate in cases
    where a full scale input causes a perturbation above full scale at the output.
    To avoid this scenario, ensure that the input amplitude is always 3.5 dB below full scale.

* By default each conversion attenuates the signal by 3.1 dB (3.74 dB for
    the src_ds3_voice/src_us3_voice filter, which has 0.64 dB of passband ripple) so that
    full-scale sinusoidal inputs with intersample peaks do not saturate. Set the CMake variable
    ``LIB_SRC_COEFS`` to ``ABSOLUTE`` to keep the output level equal to the input level; full-scale
    inputs with intersample peaks then saturate.

*  Inputting non-sinusoidal 0 dB FS signals into filters with saturation support (eg. ASRC and SSRC)
    can potentially cause clipping in the filter banks due to the `Gibbs phenomenon <https://en.wikipedia.org/wiki/Gibbs_phenomenon>`_,
    including with the default 3.1 dB of headroom.
    Validate peak levels with the intended signals and apply enough input attenuation to keep all filter stages below full scale.

****************
Development repo
****************

* `lib_src <https://www.github.com/xmos/lib_src>`_

**************
Required tools
**************

* XMOS XTC Tools: 15.3.1

*********************************
Required libraries (dependencies)
*********************************

* `lib_logging <https://www.xmos.com/file/lib_logging>`_
* `lib_basix <https://github.com/xmos/lib_basix>`_

*************************
Related application notes
*************************

* `AN02003: SPDIF/ADAT/I2S Receive to I2S Slave Bridge with ASRC <https://www.xmos.com/file/an02003>`_
* `AN02034: Making a sample rate converter for xcore <https://www.xmos.com/file/an02034-making-your-own-sample-rate-converter-on-xcore/>`_

*******
Support
*******

This package is supported by XMOS Ltd. Issues can be raised against the software at: http://www.xmos.com/support

