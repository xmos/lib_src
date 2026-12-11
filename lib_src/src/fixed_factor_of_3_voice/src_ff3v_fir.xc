// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
//
// This file is generated using lib_src.voice.generate
// python -m lib_src.voice.generate ff3v -o <output_dir>
//
// Do not modify it directly, changes may be overwritten!
//

#include "src_ff3v_fir.h"
#include <stdint.h>

/** Q30 coefficients for use with src_ds3_voice and src_us3_voice functions */
static const int32_t [[aligned(8)]] src_ff3v_fir_coefs_i[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE] = {
    {
            30476,    -15148359,      2790137,     -2916248,      2272579,     -1386579,
          -128272,      2675913,     -7084137,     15630651,    -38581749,    332127137,
         77280755,    -39128146,     27198231,    -20935558,     16786765,    -13705700,
         11325811,     -9621040,      8414884,    -14274088,     -4296715,      1041471,
    },
    {
          1416811,    -10521648,     -6988603,      5707523,     -7617051,     10312884,
        -14177555,     19695520,    -28019044,     42233395,    -73908032,    227169703,
        227169703,    -73908032,     42233395,    -28019044,     19695520,    -14177555,
         10312884,     -7617051,      5707523,     -6988603,    -10521648,      1416811,
    },
    {
          1041471,     -4296715,    -14274088,      8414884,     -9621040,     11325811,
        -13705700,     16786765,    -20935558,     27198231,    -39128146,     77280755,
        332127137,    -38581749,     15630651,     -7084137,      2675913,      -128272,
         -1386579,      2272579,     -2916248,      2790137,    -15148359,        30476,
    },
};

unsafe {
    const int32_t (* unsafe src_ff3v_fir_coefs_c)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_i;
}

const int32_t (*src_ff3v_fir_coefs_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_i;
