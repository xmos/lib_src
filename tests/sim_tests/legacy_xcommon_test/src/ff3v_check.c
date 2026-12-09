// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#include <stdint.h>
#include "src.h"

#if SRC_COEFS_ABSOLUTE_LEVEL
#define ff3v_coefs_ds src_ff3v_fir_coefs_ds_abs
#else
#define ff3v_coefs_ds src_ff3v_fir_coefs_ds_hr
#endif

// Runs one src_ds3_voice output on silence with the table of the selected coefficient set,
// so the application links only if it sees the set that lib_src was built with
int ff3v_check(void)
{
    static int32_t state[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE]
        __attribute__((aligned(8)));
    int64_t sum = 0;
    for (int r = 0; r < SRC_FF3V_FIR_NUM_PHASES - 1; r++)
    {
        sum = src_ds3_voice_add_sample(sum, state[r], ff3v_coefs_ds[r], 0);
    }
    sum = src_ds3_voice_add_final_sample(sum, state[SRC_FF3V_FIR_NUM_PHASES - 1],
                                         ff3v_coefs_ds[SRC_FF3V_FIR_NUM_PHASES - 1], 0);
    return sum != 0;
}
