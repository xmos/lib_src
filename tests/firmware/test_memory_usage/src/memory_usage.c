// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#include <stdint.h>

#define SSRC_N_CHANNELS 2
#define SSRC_N_IN_SAMPLES 4
#define SSRC_N_OUT_IN_RATIO_MAX 5
#define ASRC_N_OUT_IN_RATIO_MAX 5
#define ASRC_TASK_FIFO_DEPTH 50

#include "asrc_task_config.h"
#include "asrc_task.h"
#include "src.h"
#include "asynchronous_fifo.h"
#include "asrc_timestamp_interpolation.h"
#include "src_low_level.h"
#include "src_poly.h"
#include "src_ff3_fir_coefs.h"
#include "src_rat_fir_coefs.h"
#include "src_ff3v_fir.h"

#if SRC_COEFS_ABSOLUTE_LEVEL
#define ff3_coefs     src_ff3_fir_coefs_abs
#define rat_ds_coefs  src_rat_fir_ds_coefs_abs
#define rat_us_coefs  src_rat_fir_us_coefs_abs
#else
#define ff3_coefs     src_ff3_fir_coefs_hr
#define rat_ds_coefs  src_rat_fir_ds_coefs_hr
#define rat_us_coefs  src_rat_fir_us_coefs_hr
#endif

/*
 * Build-only memory measurement, not a runnable application. CMakeLists.txt
 * lists the MEMORY_USAGE_API numeric selectors and their profile names.
 * Each profile is built twice: MEMORY_USAGE_ENABLED selects the API calls;
 * the matching baseline keeps the same application storage without them.
 */
#ifndef MEMORY_USAGE_API
#error MEMORY_USAGE_API must select one API profile
#endif
#ifndef MEMORY_USAGE_ENABLED
#error MEMORY_USAGE_ENABLED must select a profile or its baseline
#endif

/* Static application-owned state and buffers are subtracted with the baseline. */
#if MEMORY_USAGE_API == 1
static struct {
    asrc_state_t state[ASRC_N_CHANNELS];
    int stack[ASRC_N_CHANNELS][ASRC_STACK_LENGTH_MULT * ASRC_N_IN_SAMPLES];
    asrc_ctrl_t ctrl[ASRC_N_CHANNELS];
    asrc_adfir_coefs_t coefs;
    int input[ASRC_N_IN_SAMPLES * ASRC_N_CHANNELS];
    int output[ASRC_N_IN_SAMPLES * ASRC_N_OUT_IN_RATIO_MAX * ASRC_N_CHANNELS];
} app;
#elif MEMORY_USAGE_API == 2
static struct {
    ssrc_state_t state[SSRC_N_CHANNELS];
    int stack[SSRC_N_CHANNELS][SSRC_STACK_LENGTH_MULT * SSRC_N_IN_SAMPLES];
    ssrc_ctrl_t ctrl[SSRC_N_CHANNELS];
    int input[SSRC_N_IN_SAMPLES * SSRC_N_CHANNELS];
    int output[SSRC_N_IN_SAMPLES * SSRC_N_OUT_IN_RATIO_MAX * SSRC_N_CHANNELS];
} app;
#elif MEMORY_USAGE_API == 3
static struct {
    int delay[2 * SRC_FF3_DS3_N_COEFS];
    int input[3];
    int output;
    src_ds3_ctrl_t ctrl;
} app;
#elif MEMORY_USAGE_API == 4
static struct {
    int delay[2 * (SRC_FF3_OS3_N_COEFS / SRC_FF3_OS3_N_PHASES)];
    src_os3_ctrl_t ctrl;
} app;
#elif MEMORY_USAGE_API == 5
static struct {
    int32_t voice[SRC_FF3V_FIR_NUM_PHASES][SRC_FF3V_FIR_TAPS_PER_PHASE];
} app;
#elif MEMORY_USAGE_API == 6
static struct {
    int32_t in3[3], out3[3];
    int32_t coefs24[3][24], state24[3][24];
    int32_t state32[3][32];
    int32_t state48[48];
} app;
#elif MEMORY_USAGE_API == 7
static struct {
    int64_t storage[ASYNCHRONOUS_FIFO_INT64_ELEMENTS(16, 2)];
    int32_t samples[2];
    asrc_ctrl_t ctrl;
} app;
#elif MEMORY_USAGE_API == 9
static struct {
    int64_t storage[ASYNCHRONOUS_FIFO_INT64_ELEMENTS(
        ASRC_TASK_FIFO_DEPTH, MAX_ASRC_CHANNELS_TOTAL)];
    asrc_in_out_t io;
} app;
#else
#error Unsupported MEMORY_USAGE_API
#endif

#if MEMORY_USAGE_API == 9 && MEMORY_USAGE_ENABLED
ASRC_TASK_ISR_CALLBACK_ATTR
unsigned memory_usage_receive_callback(chanend_t channel, asrc_in_out_t *asrc_io,
                                       unsigned *new_input_rate)
{
    (void)channel;
    (void)asrc_io;
    (void)new_input_rate;
    return 0;
}
#endif

int main(void)
{
    /* The shared probe lifts the call path above the startup stack minimum. */
    int stack_probe[128];
    /* Prevent the compiler and linker from discarding baseline storage. */
    __asm__ volatile("" : : "r" (&app), "r" (stack_probe) : "memory");
#if MEMORY_USAGE_ENABLED
#if MEMORY_USAGE_API == 1
    asrc_ctrl_t *ctrl = app.ctrl;
    for (unsigned channel = 0; channel < ASRC_N_CHANNELS; ++channel) {
        ctrl[channel].psState = &app.state[channel];
        ctrl[channel].piStack = app.stack[channel];
        ctrl[channel].piADCoefs = app.coefs.iASRCADFIRCoefs;
    }
    uint64_t ratio = asrc_init(FS_CODE_44, FS_CODE_48, ctrl,
                               ASRC_N_CHANNELS, ASRC_N_IN_SAMPLES, OFF);
    return (int)asrc_process(app.input, app.output, ratio, ctrl);
#elif MEMORY_USAGE_API == 2
    ssrc_ctrl_t *ctrl = app.ctrl;
    for (unsigned channel = 0; channel < SSRC_N_CHANNELS; ++channel) {
        ctrl[channel].psState = &app.state[channel];
        ctrl[channel].piStack = app.stack[channel];
    }
    ssrc_init(FS_CODE_44, FS_CODE_48, ctrl,
              SSRC_N_CHANNELS, SSRC_N_IN_SAMPLES, OFF);
    return (int)ssrc_process(app.input, app.output, ctrl);
#elif MEMORY_USAGE_API == 3
    src_ds3_ctrl_t *ctrl = &app.ctrl;
    ctrl->delay_base = app.delay;
    ctrl->in_data = app.input;
    ctrl->out_data = &app.output;
    src_ds3_init(ctrl);
    src_ds3_sync(ctrl);
    return (int)src_ds3_proc(ctrl);
#elif MEMORY_USAGE_API == 4
    src_os3_ctrl_t *ctrl = &app.ctrl;
    ctrl->delay_base = app.delay;
    src_os3_init(ctrl);
    src_os3_sync(ctrl);
    src_os3_input(ctrl);
    return (int)src_os3_proc(ctrl);
#elif MEMORY_USAGE_API == 5
    int32_t (*data)[SRC_FF3V_FIR_TAPS_PER_PHASE] = app.voice;
    int32_t sample = 0;
    int64_t sum = src_ds3_voice_add_sample(0, data[0], src_ff3v_fir_coefs[0], sample);
    sum = src_ds3_voice_add_final_sample(sum, data[1], src_ff3v_fir_coefs[1], sample);
    sample = src_us3_voice_input_sample(data[2], src_ff3v_fir_coefs[2], sample);
    return sample + (int32_t)src_us3_voice_get_next_sample(data[2], src_ff3v_fir_coefs[0])
           + (int)sum;
#elif MEMORY_USAGE_API == 6
    int32_t *in3 = app.in3, *out3 = app.out3;
    int32_t (*coefs24)[24] = app.coefs24, (*state24)[24] = app.state24;
    int32_t (*state32)[32] = app.state32, *state48 = app.state48;
    push_s32_48t(state48, in3[0]);
    src_ff3_72t_ds(in3, out3, coefs24, state24);
    src_ff3_72t_us(in3, out3, coefs24, state24[0]);
    src_ff3_96t_ds(in3, out3, ff3_coefs, state32);
    src_ff3_96t_us(in3, out3, ff3_coefs, state32[0]);
    src_rat_2_3_96t_ds(in3, out3, rat_ds_coefs, state48);
    src_rat_3_2_96t_us(in3, out3, rat_us_coefs, state32[0]);
    int64_t acc = conv_s32_24t(0, state24[0], coefs24[0]);
    acc = fir_s32_24t(acc, state24[0], coefs24[0], in3[0]);
    acc = conv_s32_32t(acc, state32[0], ff3_coefs[0]);
    acc = fir_s32_32t(acc, state32[0], ff3_coefs[0], in3[0]);
    acc = fir_s32_48t(acc, state48, rat_ds_coefs[0], in3[0]);
    return (int)acc;
#elif MEMORY_USAGE_API == 7
    int32_t *samples = app.samples;
    asynchronous_fifo_t *fifo = (asynchronous_fifo_t *)app.storage;
    asynchronous_fifo_init(fifo, 2, 16);
    asynchronous_fifo_init_PID_fs_codes(fifo, FS_CODE_44, FS_CODE_48);
    asynchronous_fifo_init_PID_raw(fifo, 30000000, 250, 2083);
    asynchronous_fifo_reset_producer(fifo);
    asynchronous_fifo_reset_consumer(fifo);
    int32_t ratio = asynchronous_fifo_producer_put(fifo, samples, 1, 0);
    asynchronous_fifo_consumer_get(fifo, samples, 0);
    asynchronous_fifo_exit(fifo);
    return (int)ratio + asrc_timestamp_interpolation(0, &app.ctrl, 48000);
#elif MEMORY_USAGE_API == 9
    asrc_in_out_t *asrc_io = &app.io;
    asynchronous_fifo_t *fifo = (asynchronous_fifo_t *)app.storage;
    init_asrc_io_callback(asrc_io, memory_usage_receive_callback);
    asrc_task((chanend_t)0, asrc_io, fifo, ASRC_TASK_FIFO_DEPTH);
    reset_asrc_fifo_consumer(fifo);
    send_asrc_input_samples_default((chanend_t)0, 48000, 0,
                                    MAX_ASRC_CHANNELS_TOTAL, asrc_io->input_samples[0]);
    return pull_samples(asrc_io, fifo, asrc_io->output_samples, 48000, 0);
#endif
#else
    return 0;
#endif
}
