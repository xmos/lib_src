// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// Scalar 72 tap voice SRC calls, so the XS3 build can time them next to the VPU ones
#define SRC_USE_VPU 0

#include <stdint.h>

#include "src_poly.h"

#define NOINLINE __attribute__((noinline))

static int32_t scalar_in[3] = {0x01234567, -0x01234567, 0x00765432};
// External linkage keeps the stores to scalar_out, and so the inline APIs' output stages.
int32_t scalar_out[3];
// The assembly uses double word loads and stores on the delay lines
static int32_t ALIGNMENT(8) scalar_state_ds[COEFFS_SRC_DS_3_72T_REMEZ_NUM_PHASES][COEFFS_SRC_DS_3_72T_REMEZ_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) scalar_state_us[COEFFS_SRC_DS_3_72T_REMEZ_TAPS_PER_PHASE];

NOINLINE void call_src_ds_3_72t_scalar(void)
{
    src_ds_3_72t(scalar_in, scalar_out, coeffs_src_ds_3_72t_remez, scalar_state_ds);
}

NOINLINE void call_src_us_3_72t_scalar(void)
{
    src_us_3_72t(scalar_in, scalar_out, coeffs_src_us_3_72t_remez, scalar_state_us);
}
