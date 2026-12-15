// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// Voice SRC round trip: sig_48k.bin -> sig_c_16k.bin (sig_c_32k.bin for TEST_RAT) -> sig_c_48k.bin.
// With sig_16k.bin (sig_32k.bin) present the upsampler takes it as input instead of the downsampler output.
// One of TEST_FF3V, TEST_FF3_72T, TEST_FF3_96T or TEST_RAT selects the filter.

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

#include "src_poly.h"

#if defined(TEST_RAT)

#include "src_rat_fir_coefs.h"
#define MID_PER_FRAME   2 // 32 kHz samples per three 48 kHz samples
#define MID_FILE        "sig_c_32k.bin"
#define MID_IN_FILE     "sig_32k.bin"
static int32_t ALIGNMENT(8) state_ds[SRC_RAT_FIR_TAPS_PER_PHASE_DS];
static int32_t ALIGNMENT(8) state_us[SRC_RAT_FIR_TAPS_PER_PHASE_US];
#define DOWNSAMPLE(in, out) src_rat_2_3_96t_ds(in, out, src_rat_fir_ds_coefs, state_ds)
#define UPSAMPLE(in, out)   src_rat_3_2_96t_us(in, out, src_rat_fir_us_coefs, state_us)

#else // fixed factor of 3

#if defined(TEST_FF3V)
#include "src_ff3v_fir_coefs.h"
#define COEFS           src_ff3v_fir_coefs
#define TAPS_PER_PHASE  SRC_FF3V_FIR_TAPS_PER_PHASE
#elif defined(TEST_FF3_72T)
#include "test_src_72t_coefs.h"
#define COEFS           test_src_72t_coefs
#define TAPS_PER_PHASE  TEST_SRC_72T_TAPS_PER_PHASE
#elif defined(TEST_FF3_96T)
#include "test_src_96t_coefs.h"
#define COEFS           test_src_96t_coefs
#define TAPS_PER_PHASE  TEST_SRC_96T_TAPS_PER_PHASE
#else
#error Define one of TEST_FF3V, TEST_FF3_72T, TEST_FF3_96T or TEST_RAT
#endif

#define MID_PER_FRAME   1 // 16 kHz samples per three 48 kHz samples
#define MID_FILE        "sig_c_16k.bin"
#define MID_IN_FILE     "sig_16k.bin"
// The kernels use double word loads and stores on the delay lines
static int32_t ALIGNMENT(8) state_ds[3][TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us[TAPS_PER_PHASE];

#if TAPS_PER_PHASE == 24
#define DOWNSAMPLE(in, out) src_ff3_72t_ds(in, out, COEFS, state_ds)
#define UPSAMPLE(in, out)   src_ff3_72t_us(in, out, COEFS, state_us)
#elif TAPS_PER_PHASE == 32
#define DOWNSAMPLE(in, out) src_ff3_96t_ds(in, out, COEFS, state_ds)
#define UPSAMPLE(in, out)   src_ff3_96t_us(in, out, COEFS, state_us)
#else
#error Number of taps not supported
#endif

#endif // TEST_RAT

#define IN_PER_FRAME    3 // 48 kHz samples per frame
#define BLOCK_FRAMES    160 // 10 ms

static FILE * open_(const char * filename, const char * mode)
{
    FILE * fp = fopen(filename, mode);
    if(fp == NULL)
    {
        printf("Error while opening file\n");
        printf("%s\n", filename);
        exit(1);
    }
    return fp;
}

int main()
{
    FILE * in_48k_fp = open_("sig_48k.bin", "rb");
    FILE * in_mid_fp = fopen(MID_IN_FILE, "rb");
    FILE * out_mid_fp = open_(MID_FILE, "wb");
    FILE * out_48k_fp = open_("sig_c_48k.bin", "wb");

    fseek(in_48k_fp, 0, SEEK_END);
    int in_len = ftell(in_48k_fp) / sizeof(int32_t);
    fseek(in_48k_fp, 0, SEEK_SET);
    int num_frames = in_len / IN_PER_FRAME;

    // xsim host file I/O gets slower per call as the files grow, so move data
    // in blocks rather than one frame at a time.
    static int32_t in_48k[BLOCK_FRAMES * IN_PER_FRAME];
    static int32_t in_mid[BLOCK_FRAMES * MID_PER_FRAME];
    static int32_t out_mid[BLOCK_FRAMES * MID_PER_FRAME];
    static int32_t out_48k[BLOCK_FRAMES * IN_PER_FRAME];
    int32_t * us_in = (in_mid_fp != NULL) ? in_mid : out_mid;

    for(int i = 0; i < num_frames; i += BLOCK_FRAMES)
    {
        int n = (num_frames - i < BLOCK_FRAMES) ? (num_frames - i) : BLOCK_FRAMES;
        fread(in_48k, sizeof(int32_t), n * IN_PER_FRAME, in_48k_fp);
        if(in_mid_fp != NULL)
        {
            fread(in_mid, sizeof(int32_t), n * MID_PER_FRAME, in_mid_fp);
        }

        for(int j = 0; j < n; j++)
        {
            DOWNSAMPLE(&in_48k[j * IN_PER_FRAME], &out_mid[j * MID_PER_FRAME]);
            UPSAMPLE(&us_in[j * MID_PER_FRAME], &out_48k[j * IN_PER_FRAME]);
        }

        fwrite(out_mid, sizeof(int32_t), n * MID_PER_FRAME, out_mid_fp);
        fwrite(out_48k, sizeof(int32_t), n * IN_PER_FRAME, out_48k_fp);
    }

    fclose(in_48k_fp);
    if(in_mid_fp != NULL)
    {
        fclose(in_mid_fp);
    }
    fclose(out_mid_fp);
    fclose(out_48k_fp);

    return 0;
}
