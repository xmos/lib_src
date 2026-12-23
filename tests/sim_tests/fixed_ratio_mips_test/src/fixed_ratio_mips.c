// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// Times the fixed ratio SRC API calls under xsim. For each call it prints
// the reference timer ticks taken by REPS calls, less the ticks taken by REPS
// calls to an empty function, so loop and call overheads cancel.

#include <stdint.h>
#include <stdio.h>
#include <xcore/hwtimer.h>

#include "src.h"
#if defined(__XS3A__)
#include "src_poly.h"
#endif

#define REPS 1000
#define NOINLINE __attribute__((noinline))

static int hifi_delay_ds3[2 * SRC_FF3_DS3_N_COEFS];
static int hifi_delay_os3[2 * (SRC_FF3_OS3_N_COEFS / SRC_FF3_OS3_N_PHASES)];
static int hifi_in[3] = {0x01234567, -0x01234567, 0x00765432};
static int hifi_out;
static src_ds3_ctrl_t ds3_ctrl;
static src_os3_ctrl_t os3_ctrl;

// Built with SRC_USE_VPU=0 in fixed_ratio_mips_scalar.c
void call_src_ds_3_72t_scalar(void);
void call_src_us_3_72t_scalar(void);

#if defined(__XS3A__)
static int32_t vpu_in[3] = {0x01234567, -0x01234567, 0x00765432};
// External linkage keeps the stores to vpu_out, and so the inline APIs' output stages.
int32_t vpu_out[3];
static int32_t ALIGNMENT(8) state_ds_3_96t[COEFFS_SRC_DS_3_96T_NUM_PHASES][COEFFS_SRC_DS_3_96T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us_3_96t[COEFFS_SRC_DS_3_96T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_ds_2_3_96t[COEFFS_SRC_DS_2_3_96T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us_3_2_96t[COEFFS_SRC_US_3_2_96T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_ds_2_3_48t[COEFFS_SRC_DS_2_3_48T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us_3_2_48t[COEFFS_SRC_US_3_2_48T_TAPS_PER_PHASE];
#endif

static NOINLINE void call_empty(void)
{
    __asm__ volatile("");
}

// One 16 kHz output sample from three 48 kHz input samples
static NOINLINE void call_src_ds3_proc(void)
{
    src_ds3_proc(&ds3_ctrl);
}

// One 16 kHz input sample to three 48 kHz output samples. src_os3_proc's cost
// depends on the delay line alignment, which only src_os3_input advances.
static NOINLINE void call_src_os3_frame(void)
{
    os3_ctrl.in_data = hifi_in[0];
    src_os3_input(&os3_ctrl);
    for (unsigned i = 0; i < SRC_FF3_OS3_N_PHASES; i++) {
        src_os3_proc(&os3_ctrl);
        hifi_out = os3_ctrl.out_data;
    }
}

#if defined(__XS3A__)
static int32_t ALIGNMENT(8) state_ds_3_72t[COEFFS_SRC_DS_3_72T_NUM_PHASES][COEFFS_SRC_DS_3_72T_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us_3_72t[COEFFS_SRC_DS_3_72T_TAPS_PER_PHASE];

static NOINLINE void call_src_ds_3_72t(void)
{
    src_ds_3_72t(vpu_in, vpu_out, coeffs_src_ds_3_72t, state_ds_3_72t);
}

static NOINLINE void call_src_us_3_72t(void)
{
    src_us_3_72t(vpu_in, vpu_out, coeffs_src_us_3_72t, state_us_3_72t);
}

static NOINLINE void call_src_ds_3_96t(void)
{
    src_ds_3_96t(vpu_in, vpu_out, coeffs_src_ds_3_96t, state_ds_3_96t);
}

static NOINLINE void call_src_us_3_96t(void)
{
    src_us_3_96t(vpu_in, vpu_out, coeffs_src_us_3_96t, state_us_3_96t);
}

static NOINLINE void call_src_ds_2_3_96t(void)
{
    src_ds_2_3_96t(vpu_in, vpu_out, coeffs_src_ds_2_3_96t, state_ds_2_3_96t);
}

static NOINLINE void call_src_us_3_2_96t(void)
{
    src_us_3_2_96t(vpu_in, vpu_out, coeffs_src_us_3_2_96t, state_us_3_2_96t);
}

static NOINLINE void call_src_ds_2_3_48t(void)
{
    src_ds_2_3_48t(vpu_in, vpu_out, coeffs_src_ds_2_3_48t, state_ds_2_3_48t);
}

static NOINLINE void call_src_us_3_2_48t(void)
{
    src_us_3_2_48t(vpu_in, vpu_out, coeffs_src_us_3_2_48t, state_us_3_2_48t);
}
#endif

#define TIME_CALLS(timer, fn) ({                    \
    uint32_t start = hwtimer_get_time(timer);       \
    for (unsigned i = 0; i < REPS; i++) {           \
        fn();                                       \
    }                                               \
    hwtimer_get_time(timer) - start;                \
})

#define REPORT(timer, empty, suite, name)                               \
    printf("fixed_ratio_mips %s %s %lu %d\n", suite, #name,             \
           (unsigned long)(TIME_CALLS(timer, call_##name) - (empty)), REPS)

int main(void)
{
    ds3_ctrl.delay_base = hifi_delay_ds3;
    ds3_ctrl.in_data = hifi_in;
    ds3_ctrl.out_data = &hifi_out;
    os3_ctrl.delay_base = hifi_delay_os3;
    if (src_ds3_init(&ds3_ctrl) != SRC_FF3_NO_ERROR
            || src_os3_init(&os3_ctrl) != SRC_FF3_NO_ERROR) {
        return 1;
    }

    hwtimer_t timer = hwtimer_alloc();
    uint32_t empty = TIME_CALLS(timer, call_empty);

    REPORT(timer, empty, "fixed_hifi", src_ds3_proc);
    REPORT(timer, empty, "fixed_hifi", src_os3_frame);
    printf("fixed_ratio_mips %s %s %lu %d\n", "fixed_voice_scalar", "src_ds_3_72t",
           (unsigned long)(TIME_CALLS(timer, call_src_ds_3_72t_scalar) - empty), REPS);
    printf("fixed_ratio_mips %s %s %lu %d\n", "fixed_voice_scalar", "src_us_3_72t",
           (unsigned long)(TIME_CALLS(timer, call_src_us_3_72t_scalar) - empty), REPS);
#if defined(__XS3A__)
    REPORT(timer, empty, "fixed_voice", src_ds_3_72t);
    REPORT(timer, empty, "fixed_voice", src_us_3_72t);
    REPORT(timer, empty, "fixed_voice", src_ds_3_96t);
    REPORT(timer, empty, "fixed_voice", src_us_3_96t);
    REPORT(timer, empty, "fixed_voice", src_ds_2_3_96t);
    REPORT(timer, empty, "fixed_voice", src_us_3_2_96t);
    REPORT(timer, empty, "fixed_voice", src_ds_2_3_48t);
    REPORT(timer, empty, "fixed_voice", src_us_3_2_48t);
#endif

    hwtimer_free(timer);
    return 0;
}
