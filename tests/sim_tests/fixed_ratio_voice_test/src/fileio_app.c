// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

// Voice SRC round trip: sig_48k.bin -> sig_c_16k.bin (sig_c_32k.bin for TEST_3_2_96T_KAISER)
// -> sig_c_48k.bin. With sig_16k.bin (sig_32k.bin) present the upsampler takes it as input
// instead of the downsampler output. One of TEST_3_72T_REMEZ, TEST_3_72T_KAISER,
// TEST_3_96T_KAISER or TEST_3_2_96T_KAISER selects the filter.

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

#include "src_poly.h"

#if defined(TEST_3_2_96T_KAISER)

#define MID_PER_FRAME   2 // 32 kHz samples per three 48 kHz samples
#define MID_FILE        "sig_c_32k.bin"
#define MID_IN_FILE     "sig_32k.bin"
static int32_t ALIGNMENT(8) state_ds[COEFFS_SRC_DS_2_3_96T_KAISER_TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us[COEFFS_SRC_US_3_2_96T_KAISER_TAPS_PER_PHASE];
#define DOWNSAMPLE(in, out) src_ds_2_3_96t(in, out, coeffs_src_ds_2_3_96t_kaiser, state_ds)
#define UPSAMPLE(in, out)   src_us_3_2_96t(in, out, coeffs_src_us_3_2_96t_kaiser, state_us)

#else // factor of 3

#if defined(TEST_3_72T_REMEZ)
#define COEFFS_DS       coeffs_src_ds_3_72t_remez
#define COEFFS_US       coeffs_src_us_3_72t_remez
#define TAPS_PER_PHASE  COEFFS_SRC_DS_3_72T_REMEZ_TAPS_PER_PHASE
#elif defined(TEST_3_72T_KAISER)
#include "coeffs_src_3_72t_kaiser.h"
#define COEFFS_DS       coeffs_src_ds_3_72t_kaiser
#define COEFFS_US       coeffs_src_us_3_72t_kaiser
#define TAPS_PER_PHASE  COEFFS_SRC_DS_3_72T_KAISER_TAPS_PER_PHASE
#elif defined(TEST_3_96T_KAISER)
#define COEFFS_DS       coeffs_src_ds_3_96t_kaiser
#define COEFFS_US       coeffs_src_us_3_96t_kaiser
#define TAPS_PER_PHASE  COEFFS_SRC_DS_3_96T_KAISER_TAPS_PER_PHASE
#else
#error Define one of TEST_3_72T_REMEZ, TEST_3_72T_KAISER, TEST_3_96T_KAISER or TEST_3_2_96T_KAISER
#endif

#define MID_PER_FRAME   1 // 16 kHz samples per three 48 kHz samples
#define MID_FILE        "sig_c_16k.bin"
#define MID_IN_FILE     "sig_16k.bin"
// The kernels use double word loads and stores on the delay lines
static int32_t ALIGNMENT(8) state_ds[3][TAPS_PER_PHASE];
static int32_t ALIGNMENT(8) state_us[TAPS_PER_PHASE];

#if TAPS_PER_PHASE == 24
#define DOWNSAMPLE(in, out) src_ds_3_72t(in, out, COEFFS_DS, state_ds)
#define UPSAMPLE(in, out)   src_us_3_72t(in, out, COEFFS_US, state_us)
#elif TAPS_PER_PHASE == 32
#define DOWNSAMPLE(in, out) src_ds_3_96t(in, out, COEFFS_DS, state_ds)
#define UPSAMPLE(in, out)   src_us_3_96t(in, out, COEFFS_US, state_us)
#else
#error Number of taps not supported
#endif

#endif // TEST_3_2_96T_KAISER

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
