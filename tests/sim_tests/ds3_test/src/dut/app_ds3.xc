// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
// Downsample by factor of 3 example
// Uses Signed 32b Integer format

// Include files
#include <stdio.h>
#include <stdlib.h>
#include <xs1.h>
#include <stdint.h>
#include "src.h"

#define NUM_CHANNELS  2

// Largest number of input samples per channel
#define MAX_IN_SAMPLES 8000
int32_t in_data[NUM_CHANNELS][MAX_IN_SAMPLES];
int32_t out_data[NUM_CHANNELS][MAX_IN_SAMPLES / 3];

// Reads up to n int32 samples and returns the number read
int read_bin_file(char *fname, int32_t data[], size_t n)
{
    FILE * movable f;
    if ((f = fopen((char *)fname, "rb")) == NULL)
    {
        printf("Error while opening input file, %s", fname);
        exit(1);
    }
    int count = fread(&data[0], sizeof(int32_t), n, f);
    fclose(move(f));
    return count;
}

void write_bin_file(char *fname, int32_t data[], size_t n)
{
    FILE * movable f;
    if ((f = fopen((char *)fname, "wb")) == NULL)
    {
        printf("Error while opening output file, %s", fname);
        exit(1);
    }
    fwrite(&data[0], sizeof(int32_t), n, f);
    fclose(move(f));
}


int main(void)
{
    // Channel n reads in<n>.bin and writes out<n>.bin in the working directory
    int n0 = read_bin_file("in0.bin", in_data[0], MAX_IN_SAMPLES);
    int n1 = read_bin_file("in1.bin", in_data[1], MAX_IN_SAMPLES);
    int num_output_samples = (n0 < n1 ? n0 : n1) / 3;


    unsafe {
        src_ff3_return_code_t return_code = SRC_FF3_NO_ERROR;

        // Input data for both channels
        const int32_t * unsafe input_data[NUM_CHANNELS] = {in_data[0], in_data[1]};

        // Output samples
        int32_t output_data[NUM_CHANNELS];

        // DS3 instances variables
        // -----------------------
        // State and Control structures (one for each channel)
        int                 src_ds3_delay[NUM_CHANNELS][SRC_FF3_DS3_N_COEFS<<1];
        src_ds3_ctrl_t      src_ds3_ctrl[NUM_CHANNELS];

        //Init DS3
        for (int i=0; i<NUM_CHANNELS; i++) {

            printf("Init ds3 channel %d\n", i);
            // Process init
            // ------------
            // Set delay line base to ctrl structure
            src_ds3_ctrl[i].delay_base = src_ds3_delay[i];

            // Init instance
            if (src_ds3_init(&src_ds3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                printf("Error on init\n");
                return_code = SRC_FF3_ERROR;
            }

            // Sync (i.e. clear data)
            // ----
            if (src_ds3_sync(&src_ds3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                printf("Error on sync\n");
                return_code = SRC_FF3_ERROR;
            }

        }

        for (int s=0; s<num_output_samples; s++) {
            for (int i=0; i<NUM_CHANNELS; i++) {
                // Set input and output data pointers for the DS3
                src_ds3_ctrl[i].in_data            = (int *)input_data[i];
                src_ds3_ctrl[i].out_data           = (int *)&output_data[i];

                // Do the sample rate conversion on three input samples
                if (src_ds3_proc(&src_ds3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                    printf("Error on ds3 process\n");
                    return_code = SRC_FF3_ERROR;
                }
                input_data[i] += 3; // Move input pointer on by 3
                out_data[i][s] = output_data[i];
            }
        }
        write_bin_file("out0.bin", out_data[0], num_output_samples);
        write_bin_file("out1.bin", out_data[1], num_output_samples);
        return (int)return_code;
    }
}
