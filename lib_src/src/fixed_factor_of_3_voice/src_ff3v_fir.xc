// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
//
// This file is generated using python -m lib_src.coefs
// python -m lib_src.voice.generate ff3v -o <output_dir>
//
// Do not modify it directly, changes may be overwritten!
//

#include "src_ff3v_fir.h"
#include <stdint.h>

#if SRC_COEFS_ABSOLUTE_LEVEL
/** Q30 absolute-level coefficients for src_ds3_voice */
static const int32_t [[aligned(8)]] src_ff3v_fir_coefs_ds_abs_i[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE] = {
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
    const int32_t (* unsafe src_ff3v_fir_coefs_ds_abs_c)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_ds_abs_i;
}

const int32_t (*src_ff3v_fir_coefs_ds_abs_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_ds_abs_i;

/** Q30 absolute-level coefficients for src_us3_voice (x3 gain included) */
static const int32_t [[aligned(8)]] src_ff3v_fir_coefs_us_abs_i[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE] = {
    {
            91427,    -45445078,      8370411,     -8748743,      6817736,     -4159738,
          -384816,      8027739,    -21252411,     46891954,   -115745247,    996381412,
        231842265,   -117384439,     81594692,    -62806675,     50360294,    -41117099,
         33977433,    -28863119,     25244653,    -42822263,    -12890144,      3124412,
    },
    {
          4250432,    -31564944,    -20965810,     17122569,    -22851154,     30938652,
        -42532664,     59086561,    -84057133,    126700184,   -221724097,    681509109,
        681509109,   -221724097,    126700184,    -84057133,     59086561,    -42532664,
         30938652,    -22851154,     17122569,    -20965810,    -31564944,      4250432,
    },
    {
          3124412,    -12890144,    -42822263,     25244653,    -28863119,     33977433,
        -41117099,     50360294,    -62806675,     81594692,   -117384439,    231842265,
        996381412,   -115745247,     46891954,    -21252411,      8027739,      -384816,
         -4159738,      6817736,     -8748743,      8370411,    -45445078,        91427,
    },
};

unsafe {
    const int32_t (* unsafe src_ff3v_fir_coefs_us_abs_c)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_us_abs_i;
}

const int32_t (*src_ff3v_fir_coefs_us_abs_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_us_abs_i;

#else
/** Q30 headroom coefficients for src_ds3_voice */
static const int32_t [[aligned(8)]] src_ff3v_fir_coefs_ds_hr_i[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE] = {
    {
            19804,     -9843959,      1813133,     -1895085,      1476805,      -901050,
           -83356,      1738906,     -4603532,     10157370,    -25071835,    215828392,
         50219868,    -25426904,     17674408,    -13604693,     10908655,     -8906466,
          7359927,     -6252104,      5468300,     -9275826,     -2792163,       676786,
    },
    {
           920696,     -6837353,     -4541451,      3708958,     -4949839,      6701690,
         -9213095,     12798871,    -18207802,     27444808,    -48028149,    147623203,
        147623203,    -48028149,     27444808,    -18207802,     12798871,     -9213095,
          6701690,     -4949839,      3708958,     -4541451,     -6837353,       920696,
    },
    {
           676786,     -2792163,     -9275826,      5468300,     -6252104,      7359927,
         -8906466,     10908655,    -13604693,     17674408,    -25426904,     50219868,
        215828392,    -25071835,     10157370,     -4603532,      1738906,       -83356,
          -901050,      1476805,     -1895085,      1813133,     -9843959,        19804,
    },
};

unsafe {
    const int32_t (* unsafe src_ff3v_fir_coefs_ds_hr_c)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_ds_hr_i;
}

const int32_t (*src_ff3v_fir_coefs_ds_hr_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_ds_hr_i;

/** Q30 headroom coefficients for src_us3_voice (x3 gain included) */
static const int32_t [[aligned(8)]] src_ff3v_fir_coefs_us_hr_i[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE] = {
    {
            59413,    -29531878,      5439400,     -5685254,      4430415,     -2703150,
          -250068,      5216719,    -13810596,     30472111,    -75215506,    647485176,
        150659605,    -76280713,     53023223,    -40814080,     32725965,    -26719398,
         22079782,    -18756313,     16404901,    -27827477,     -8376488,      2030357,
    },
    {
          2762087,    -20512058,    -13624352,     11126873,    -14849518,     20105070,
        -27639284,     38396614,    -54623407,     82334425,   -144084448,    442869608,
        442869608,   -144084448,     82334425,    -54623407,     38396614,    -27639284,
         20105070,    -14849518,     11126873,    -13624352,    -20512058,      2762087,
    },
    {
          2030357,     -8376488,    -27827477,     16404901,    -18756313,     22079782,
        -26719398,     32725965,    -40814080,     53023223,    -76280713,    150659605,
        647485176,    -75215506,     30472111,    -13810596,      5216719,      -250068,
         -2703150,      4430415,     -5685254,      5439400,    -29531878,        59413,
    },
};

unsafe {
    const int32_t (* unsafe src_ff3v_fir_coefs_us_hr_c)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_us_hr_i;
}

const int32_t (*src_ff3v_fir_coefs_us_hr_xc)[SRC_FF3V_FIR_TAPS_PER_PHASE] = src_ff3v_fir_coefs_us_hr_i;

#endif
