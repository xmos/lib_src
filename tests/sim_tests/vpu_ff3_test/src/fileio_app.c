// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>

#include "src_poly.h"
#if (NUM_TAPS == 96)
#include "test_src_96t_coefs.h"
#define downsample src_ff3_96t_ds
#define upsample src_ff3_96t_us
#define coefs TEST_SRC_96T_COEFS
#define NUM_PHASES TEST_SRC_96T_NUM_PHASES
#define NUM_TAPS_PER_PHASE TEST_SRC_96T_TAPS_PER_PHASE
#elif (NUM_TAPS == 72)
#include "test_src_72t_coefs.h"
#define downsample src_ff3_72t_ds
#define upsample src_ff3_72t_us
#define coefs TEST_SRC_72T_COEFS
#define NUM_PHASES TEST_SRC_72T_NUM_PHASES
#define NUM_TAPS_PER_PHASE TEST_SRC_72T_TAPS_PER_PHASE
#else
#error Number of taps not supported
#endif


#define BLOCK_FRAMES 160 // 10 ms at 16 kHz

const char bin_in_48k[70] = "sig_48k.bin\0";
const char bin_in_16k[70] = "sig_16k.bin\0";
const char bin_out_16k[70] = "sig_c_16k.bin\0";
const char bin_out_48k[70] = "sig_c_48k.bin\0";

FILE * open_(const char * filename, const char * mode)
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
    int32_t ALIGNMENT(8) state_ds[NUM_PHASES][NUM_TAPS_PER_PHASE] = {{0}};
    int32_t ALIGNMENT(8) state_us[NUM_TAPS_PER_PHASE] = {0};
    FILE * in_48k_fp = open_(bin_in_48k, "rb");
    FILE * out_16k_fp = open_(bin_out_16k, "wb");
    FILE * out_48k_fp = open_(bin_out_48k, "wb");
    // With sig_16k.bin present the upsampler takes it as input, otherwise the downsampler output
    FILE * in_16k_fp = fopen(bin_in_16k, "rb");

    fseek(in_48k_fp, 0, SEEK_END);
    int in_len = ftell(in_48k_fp) / sizeof(int32_t);
    fseek(in_48k_fp, 0, SEEK_SET);
    int out_len = in_len / NUM_PHASES;

    // xsim host file I/O gets slower per call as the files grow, so move data
    // in blocks rather than one frame at a time.
    static int32_t in_48k[BLOCK_FRAMES * 3];
    static int32_t in_16k[BLOCK_FRAMES];
    static int32_t out_16k[BLOCK_FRAMES];
    static int32_t out_48k[BLOCK_FRAMES * 3];
    int32_t * us_in = (in_16k_fp != NULL) ? in_16k : out_16k;

    for(int i = 0; i < out_len; i += BLOCK_FRAMES)
    {
        int n = (out_len - i < BLOCK_FRAMES) ? (out_len - i) : BLOCK_FRAMES;
        fread(in_48k, sizeof(int32_t), n * 3, in_48k_fp);
        if(in_16k_fp != NULL)
        {
            fread(in_16k, sizeof(int32_t), n, in_16k_fp);
        }

        for(int j = 0; j < n; j++)
        {
            downsample(&in_48k[j * 3], &out_16k[j], coefs, state_ds);
            upsample(&us_in[j], &out_48k[j * 3], coefs, state_us);
        }

        fwrite(out_16k, sizeof(int32_t), n, out_16k_fp);
        fwrite(out_48k, sizeof(int32_t), n * 3, out_48k_fp);
    }

    fclose(in_48k_fp);
    if(in_16k_fp != NULL)
    {
        fclose(in_16k_fp);
    }
    fclose(out_16k_fp);
    fclose(out_48k_fp);

    return 0;
}
