// Copyright 2024-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#pragma once

// The application may override these defaults in an optional src_conf.h
#ifdef __src_conf_h_exists__
    #include "src_conf.h"
#endif

/**
 * \def SRC_USE_VPU
 *
 * Selects whether the Vector Processing Unit (VPU) optimised implementations, and the
 * VPU-specific coefficient memory layouts, are used. Set to 0 to use the scalar implementations,
 * which need significantly more MIPS.
 *
 * Defaults to 1 on VPU-equipped xcore architectures (XS3 and VX4) and 0 otherwise. Setting it to
 * a non-zero value on xcore-200 (XS2) is an error.
 */
#ifndef SRC_USE_VPU
    #if defined(__XS3A__) || defined(__VX4B__)
        #define  SRC_USE_VPU    1
    #else
        #define  SRC_USE_VPU    0
    #endif
#else
    #if(defined(__XS2A__) && (SRC_USE_VPU != 0))
        #error VPU optimisation in lib_src is only available on XS3 (xcore.ai) and VX4 (xcore-400) architectures
    #endif
#endif
