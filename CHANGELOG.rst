lib_src change log
==================

UNRELEASED
----------

  * ADDED: Two coefficient sets for every filter, selected by the CMake variable
    LIB_SRC_COEFS: HEADROOM (the default) attenuates each conversion by at least
    3.1 dB, and by the filter's peak passband gain where that exceeds 0 dB, so
    full-scale signals with intersample peaks do not saturate; ABSOLUTE keeps unity
    gain. Any other value is a build error
  * ADDED: ``python -m lib_src.coefs`` generates every coefficient table for both
    sets; ``--check`` verifies the committed tables, their fs/4 peak and their
    accumulator range
  * CHANGED (breaking): src_ds3_voice and src_us3_voice no longer apply an output
    compensation. The downsampler and upsampler have separate Q30 tables with the gain
    in the coefficients (the upsampler table includes the x3 upsampling gain), and every
    output is the accumulator rounded to nearest, saturated and extracted at bit 30. The
    headroom set attenuates by 3.74 dB, which includes the filter's 0.64 dB passband
    ripple. Pass src_ff3v_fir_coefs_ds_hr (or _ds_abs) to src_ds3_voice_* and
    src_ff3v_fir_coefs_us_hr (or _us_abs) to src_us3_voice_*
  * REMOVED: src_ff3v_fir_coefs and the src_ff3v_fir_comp_* constants, replaced by
    src_ff3v_fir_coefs_ds_hr/_abs and src_ff3v_fir_coefs_us_hr/_abs
  * FIXED: src_ds3_voice and src_us3_voice outputs round to nearest instead of
    truncating; the upsampler no longer amplifies its truncation error by 6
  * FIXED: src_ds3_voice_add_final_sample returns the decimated sample sign-extended
    to int64; negative samples were zero-extended

  * ADDED: Support for VX4 (xcore-400) VPU optimisations in lib_src SSRC and ASRC
  * ADDED: Portable C implementations of the scalar SSRC/ASRC inner loops for
    xcore-400
  * ADDED: SSRC (44.1 kHz -> 48 kHz) case to the architecture self-test,
    verified against the double-precision host model on xcore.ai and xcore-400
  * CHANGED: Renamed src_mrhf_adfir_inner_loop_asm_xs3.S to
    src_mrhf_inner_loops_asm_xs3.S (contains all four VPU inner loops)
  * ADDED: Documentation note about managing input signal levels to avoid clipping
  * ADDED: Examples for SSRC and FF3 Hifi APIs
  * ADDED: Documentation for memory usage of all APIs
  * FIXED: ASRC/SSRC stack multipliers allocating too much memory
  * REMOVED: Support for legacy cmake build system
  * ADDED: lib_src.voice Python package with filter design, float models and
    coefficient generation for the voice fixed factor of 3 and 3/2 SRCs, and
    host-only model tests
  * CHANGED: Voice SRC coefficient files are now generated with
    ``python -m lib_src.coefs`` (``python -m lib_src.voice.generate`` for custom
    tap counts and names). This replaces src_ff3_fir_gen.py,
    src_rat_fir_gen.py and src_ff3v_fir_generator.py
  * REMOVED: Unused src_ff3_fir_coefs_debug and src_ff3v_fir_coefs_debug
    coefficient arrays

2.7.1
-----

  * CHANGED: Verified using XMOS XTC Tools: 15.3.1

  * Changes to dependencies:

    - lib_logging: 3.3.1 -> 3.4.0

2.7.0
-----

  * CHANGED: Documentation updates
  * CHANGED: Build examples and tests using XCommon CMake instead of XCommon
  * FIXED: Warning about "ASRC_TASK using defaults" if using lib_src without
    using asrc_task

  * Changes to dependencies:

    - lib_logging: 3.2.0 -> 3.3.1

2.6.0
-----

  * ADDED: Documentation characterising latency for ASRC and associated
    subsystems
  * ADDED: Return code on asynchronous_fifo_consumer_get() to indicate if
    samples are valid or not
  * CHANGED: ASRC task zeros pulled samples if FIFO get is not valid

2.5.0
-----

  * FIXED: Double buffer asrc_io.input_timestamp to prevent producer timestamp
    getting overwritten during asrc processing
  * REMOVED: xscope_used argument from the asynchronous_fifo_producer_put() API
  * ADDED: VPU enabled ASRC and SSRC providing a 2x speed improvement
  * ADDED: Asynchronous FIFO with phase detector and PID rate controller for
    ASRC usage
  * ADDED: Support for XCommon CMake build system
  * FIXED: Function pointer annotation avoid stack corruption when using
    multiple instances of SSRC or ASRC.
  * ADDED: ASRC task wrapper to simplify integration of ASRC blocks

  * Changes to dependencies:

    - lib_logging: 3.1.1 -> 3.2.0

    - lib_xassert: Removed dependency

2.4.0
-----

  * ADDED: Support for building the core ASRC code in the C emulator as a
    library
  * ADDED: Auto-generated ASRC and SSRC performance plots in documentation
  * ADDED: Documentation warning about overflow in XS3 optimized SRC components
  * CHANGED: Documents built under Jenkins instead of Github Actions
  * CHANGED: Tested against fwk_core v1.0.2 updated from v1.0.0

2.3.0
-----

  * ADDED: XS3 VPU optimised voice fixed factor of 3 upsampling/downsampling
  * ADDED: XS3 VPU optimised voice fixed factor of 3/2 upsampling/downsampling
  * CHANGED: OS3 uses firos3_144.dat coefficients by default inline with model
  * CHANGED: Replaced xmostest with pytest for all SRC automated tests
  * CHANGED: Used XMOS doc builder for documentation
  * CHANGED: Golden reference test signals now generated automatically by CI
  * RESOLVED: Linker warning on channel ends
  * REMOVED: AN00231 ASRC App Note. See github.com/xmos/sln_voice/examples
  * CHANGED: Increased precision of the fFsRatioDeviation used in the C emulator
    from float to double
  * CHANGED: Allow for 64 bits in the rate ratio passed to asrc_process() for
    extra precision

  * Changes to dependencies:

    - lib_logging: 2.0.1 -> 3.1.1

    - lib_xassert: 2.0.1 -> 4.1.0

2.2.0
-----

  * CHANGED: Made the FIR coefficient array that is used with the voice fixed
    factor of 3 up and down sampling functions usable from within C files as
    well as XC files.
  * CHANGED: Aligned the FIR coefficient array to an 8-byte boundary. This
    ensures that the voice fixed factor of 3 up and down sampling functions do
    not crash with a LOAD_STORE exception.
  * ADDED: Missing device attributes to the .xn file of the AN00231 app note.
  * ADDED: Minimal cmake support.

2.1.0
-----

  * CHANGED: Use XMOS Public License Version 1

2.0.1
-----

  * CHANGED: Pin Python package versions
  * REMOVED: not necessary cpanfile

2.0.0
-----

  * CHANGED: Build files updated to support new "xcommon" behavior in xwaf.

1.1.2
-----

  * CHANGED: initialisation lists to avoid warnings when building

1.1.1
-----

  * RESOLVED: correct compensation factor for voice upsampling
  * ADDED: test of voice unity gain

1.1.0
-----

  * ADDED: Fixed factor of 3 conversion functions for downsampling and
    oversampling
  * ADDED: Fixed factor of 3 downsampling function optimised for use with voice
    (reduced memory and compute footprint)
  * ADDED: Fixed factor of 3 upsampling function optimised for use with voice
    (reduced memory and compute footprint)

1.0.0
-----

  * Initial version

  * Changes to dependencies:

    - lib_logging: Added dependency 2.0.1

    - lib_xassert: Added dependency 2.0.1

