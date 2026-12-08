// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
//
// This file is generated using python -m lib_src.coefs
// python -m lib_src.voice.generate ff3v -o <output_dir>
//
// Do not modify it directly, changes may be overwritten!
//

#pragma once

#include <stdint.h>
#include "src_coefs_level.h"

#define SRC_FF3V_FIR_NUM_PHASES (3)
#define SRC_FF3V_FIR_TAPS_PER_PHASE (24)

#if SRC_COEFS_ABSOLUTE_LEVEL
#if defined(__XC__)
extern const int32_t (*src_ff3v_fir_coefs_ds_abs_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_ds_abs src_ff3v_fir_coefs_ds_abs_xc
#else
extern const int32_t (*src_ff3v_fir_coefs_ds_abs_c)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_ds_abs src_ff3v_fir_coefs_ds_abs_c
#endif
#if defined(__XC__)
extern const int32_t (*src_ff3v_fir_coefs_us_abs_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_us_abs src_ff3v_fir_coefs_us_abs_xc
#else
extern const int32_t (*src_ff3v_fir_coefs_us_abs_c)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_us_abs src_ff3v_fir_coefs_us_abs_c
#endif
#else
#if defined(__XC__)
extern const int32_t (*src_ff3v_fir_coefs_ds_hr_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_ds_hr src_ff3v_fir_coefs_ds_hr_xc
#else
extern const int32_t (*src_ff3v_fir_coefs_ds_hr_c)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_ds_hr src_ff3v_fir_coefs_ds_hr_c
#endif
#if defined(__XC__)
extern const int32_t (*src_ff3v_fir_coefs_us_hr_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_us_hr src_ff3v_fir_coefs_us_hr_xc
#else
extern const int32_t (*src_ff3v_fir_coefs_us_hr_c)[SRC_FF3V_FIR_TAPS_PER_PHASE];
#define src_ff3v_fir_coefs_us_hr src_ff3v_fir_coefs_us_hr_c
#endif
#endif
