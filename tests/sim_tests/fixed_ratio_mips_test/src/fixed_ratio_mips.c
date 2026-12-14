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
#include "src_ff3_fir_coefs.h"
#include "src_rat_fir_coefs.h"
#endif

#define REPS 1000
#define NOINLINE __attribute__((noinline))

static int hifi_delay_ds3[2 * SRC_FF3_DS3_N_COEFS];
static int hifi_delay_os3[2 * (SRC_FF3_OS3_N_COEFS / SRC_FF3_OS3_N_PHASES)];
static int hifi_in[3] = {0x01234567, -0x01234567, 0x00765432};
static int hifi_out;
static src_ds3_ctrl_t ds3_ctrl;
static src_os3_ctrl_t os3_ctrl;

// The assembly uses double word loads and stores on the delay lines
static int32_t ff3v_state[SRC_FF3V_FIR_TAPS_PER_PHASE] __attribute__((aligned(8)));
static int64_t ff3v_sum;
static int32_t ff3v_sample = 0x01234567;

#if defined(__XS3A__)
static int32_t vpu_in[3] = {0x01234567, -0x01234567, 0x00765432};
// External linkage keeps the stores to vpu_out, and so the inline APIs' output stages.
int32_t vpu_out[3];
static int32_t ALIGNMENT(8) ff3_state_ds[SRC_FF3_FIR_NUM_PHASES][SRC_FF3_FIR_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) ff3_state_us[SRC_FF3_FIR_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) rat_state_ds[SRC_RAT_FIR_TAPS_PER_PHASE_DS];
static int32_t ALIGNMENT(8) rat_state_us[SRC_RAT_FIR_TAPS_PER_PHASE_US];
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

static NOINLINE void call_src_ds3_voice_add_sample(void)
{
    ff3v_sum = src_ds3_voice_add_sample(ff3v_sum, ff3v_state, src_ff3v_fir_coefs[0], ff3v_sample);
}

static NOINLINE void call_src_ds3_voice_add_final_sample(void)
{
    ff3v_sum = src_ds3_voice_add_final_sample(ff3v_sum, ff3v_state, src_ff3v_fir_coefs[2], ff3v_sample);
}

static NOINLINE void call_src_us3_voice_input_sample(void)
{
    ff3v_sample = src_us3_voice_input_sample(ff3v_state, src_ff3v_fir_coefs[2], ff3v_sample);
}

static NOINLINE void call_src_us3_voice_get_next_sample(void)
{
    ff3v_sample = src_us3_voice_get_next_sample(ff3v_state, src_ff3v_fir_coefs[1]);
}

#if defined(__XS3A__)
static NOINLINE void call_src_ff3_96t_ds(void)
{
    src_ff3_96t_ds(vpu_in, vpu_out, src_ff3_fir_coefs, ff3_state_ds);
}

static NOINLINE void call_src_ff3_96t_us(void)
{
    src_ff3_96t_us(vpu_in, vpu_out, src_ff3_fir_coefs, ff3_state_us);
}

static NOINLINE void call_src_rat_2_3_96t_ds(void)
{
    src_rat_2_3_96t_ds(vpu_in, vpu_out, src_rat_fir_ds_coefs, rat_state_ds);
}

static NOINLINE void call_src_rat_3_2_96t_us(void)
{
    src_rat_3_2_96t_us(vpu_in, vpu_out, src_rat_fir_us_coefs, rat_state_us);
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
    REPORT(timer, empty, "fixed_voice", src_ds3_voice_add_sample);
    REPORT(timer, empty, "fixed_voice", src_ds3_voice_add_final_sample);
    REPORT(timer, empty, "fixed_voice", src_us3_voice_input_sample);
    REPORT(timer, empty, "fixed_voice", src_us3_voice_get_next_sample);
#if defined(__XS3A__)
    REPORT(timer, empty, "fixed_voice", src_ff3_96t_ds);
    REPORT(timer, empty, "fixed_voice", src_ff3_96t_us);
    REPORT(timer, empty, "fixed_voice", src_rat_2_3_96t_ds);
    REPORT(timer, empty, "fixed_voice", src_rat_3_2_96t_us);
#endif

    hwtimer_free(timer);
    return 0;
}
