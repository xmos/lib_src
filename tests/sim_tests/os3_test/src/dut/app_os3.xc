// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
// Upsample by factor of 3 example
// Uses Signed 32b Integer format

// Include files
#include <stdio.h>
#include <xs1.h>
#include <stdint.h>
#include <stdlib.h>
#include "src.h"

#define NUM_CHANNELS  2

// Largest number of input samples per channel
#define MAX_IN_SAMPLES 4000
int32_t in_data[NUM_CHANNELS][MAX_IN_SAMPLES];
int32_t out_data[NUM_CHANNELS][3 * MAX_IN_SAMPLES];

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
    int num_output_samples = 3 * (n0 < n1 ? n0 : n1);

    unsafe {
        src_ff3_return_code_t return_code = SRC_FF3_NO_ERROR;

        // Input data for both channels
        const int32_t * unsafe input_data[NUM_CHANNELS] = {in_data[0], in_data[1]};

        // OS3 instances variables
        // -----------------------
        // State and Control structures (one per channel)
        int32_t           src_os3_delay[NUM_CHANNELS][(SRC_FF3_OS3_N_COEFS/SRC_FF3_OS3_N_PHASES)<<1];        // Delay line length is 1/3rd of number of coefs as over-sampler by 3 (and double for circular buffer simulation)
        src_os3_ctrl_t    src_os3_ctrl[NUM_CHANNELS];

        //Init OS3
        for (int i=0; i<NUM_CHANNELS; i++) {

            printf("Init os3 channel %d\n", i);
            // Process init
            // ------------
            // Set delay line base to ctrl structure
            src_os3_ctrl[i].delay_base        = (int*)src_os3_delay[i];

            // Init instance
            if (src_os3_init(&src_os3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                printf("Error on init\n");
                return_code = SRC_FF3_ERROR;
            }

            // Sync (i.e. clear data)
            // ----
            if (src_os3_sync(&src_os3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                printf("Error on sync\n");
                return_code = SRC_FF3_ERROR;
            }

        }

        for (int s=0; s<num_output_samples; s++) {
            for (int i=0; i<NUM_CHANNELS; i++) {
                // Run through output samples, we read 1 input sample every 3 output samples
                // This is given when the phase member of the control structure reaches '0'

                // Check if a new input sample is needed
                // If it is needed read it into the control structure and call function to write to delay line
                // If we have reached end of file, signal it.
                if (src_os3_ctrl[i].phase == 0) {
                    src_os3_ctrl[i].in_data = *input_data[i];
                    //printf("in = %d\n", (int32_t) *input_data[i]);
                    input_data[i]++;

                    if (src_os3_input(&src_os3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                        printf("Error on os3 input\n");
                        return_code = SRC_FF3_ERROR;
                    }
                }

                // Call sample rate conversion. Always output a sample on each loop
                if (src_os3_proc(&src_os3_ctrl[i]) != SRC_FF3_NO_ERROR) {
                    printf("Error on os3 process\n");
                    return_code = -4;
                }
                out_data[i][s] = src_os3_ctrl[i].out_data;
            }
        }
        write_bin_file("out0.bin", out_data[0], num_output_samples);
        write_bin_file("out1.bin", out_data[1], num_output_samples);
        return (int)return_code;
    }
}
