// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// Scalar 72 tap voice SRC calls, so the XS3 build can time them next to the VPU ones
#define SRC_USE_VPU 0

#include <stdint.h>

#include "src_poly.h"
#include "src_ff3v_fir_coefs.h"

#define NOINLINE __attribute__((noinline))

static int32_t scalar_in[3] = {0x01234567, -0x01234567, 0x00765432};
// External linkage keeps the stores to scalar_out, and so the inline APIs' output stages.
int32_t scalar_out[3];
// The assembly uses double word loads and stores on the delay lines
static int32_t ALIGNMENT(8) scalar_state_ds[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) scalar_state_us[SRC_FF3V_FIR_TAPS_PER_PHASE];

NOINLINE void call_src_ff3_72t_ds_scalar(void)
{
    src_ff3_72t_ds(scalar_in, scalar_out, src_ff3v_fir_coefs, scalar_state_ds);
}

NOINLINE void call_src_ff3_72t_us_scalar(void)
{
    src_ff3_72t_us(scalar_in, scalar_out, src_ff3v_fir_coefs, scalar_state_us);
}
