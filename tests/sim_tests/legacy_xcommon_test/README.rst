Legacy xcommon smoke test
=========================

This standalone XC/C application checks that legacy xcommon can build and link
``lib_src`` for the XK-EVK-XU316. It also checks that:

* SSRC doubles the sample count and preserves silence when converting from
  48 kHz to 96 kHz.
* The asynchronous FIFO passes frames through in order, then reports underflow,
  enters reset, and is cleared by the producer. It also handles a reset
  requested by the consumer.
* Application code sees the coefficient set selected by ``LIB_SRC_COEFS``
  (checked at compile time), and the VPU voice tables named by
  ``SRC_FF3_FIR_COEFS``, ``SRC_RAT_FIR_DS_COEFS`` and ``SRC_RAT_FIR_US_COEFS`` link.

With the XMOS tools environment sourced and the dependencies checked out
alongside the ``lib_src`` repository, run from this directory. The test uses
local modules and reports missing dependencies without downloading them::

    xmake
    xsim bin/legacy_xcommon_test.xe
    xmake clean
    xmake LIB_SRC_COEFS=ABSOLUTE
    xsim bin/legacy_xcommon_test.xe

The Jenkins ``Legacy xcommon build`` stage uses the XTC version selected by
``TOOLS_VERSION_XS`` to build and run both coefficient sets in ``xsim``. The
stage fails if the application returns a non-zero exit code.
