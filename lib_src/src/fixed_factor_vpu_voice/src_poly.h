// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#ifndef _SRC_POLY_VPU_H_
#define _SRC_POLY_VPU_H_

#include "stdint.h"
#include "src_low_level.h"

/**
 * @brief Saturates a 64-bit accumulator to int32_t
 *
 * Done with lsats, not vlsat, so the clamp is asymmetric: [INT32_MIN, INT32_MAX].
 *
 * @param acc   64-bit accumulator, 2 * acc must fit in 64 bits
 * @return      acc saturated to the int32_t range
 */
static inline int32_t src_sat_s64_to_s32(int64_t acc)
{
    // lsats does not work with a shift of 0, so shift left by 1,
    // then saturate and extract from bit 1
    int32_t one = 1;
    int32_t ah = (int32_t)(acc >> 32) << 1;
    int32_t al = 0;
    asm("linsert %0, %1, %2, %3, 32" : "=r" (ah), "=r" (al) : "r" ((int32_t)acc), "r" (one), "0" (ah), "1" (al));
    asm("lsats %0, %1, %2" : "=r" (ah), "=r" (al) : "r" (one), "0" (ah), "1" (al));
    asm("lextract %0, %1, %2, %3, 32" : "=r" (ah) : "r" (ah), "r" (al), "r" (one));
    return ah;
}

/**
 * @brief Multiplies a 64-bit accumulator by a small gain and saturates the result to int32_t
 *
 * @param acc   64-bit accumulator
 * @param gain  Gain to apply, 2 * gain * acc must fit in 64 bits
 * @return      acc * gain saturated to the int32_t range
 */
static inline int32_t src_mul_sat_s64_to_s32(int64_t acc, int32_t gain)
{
    // lsats does not work with a shift of 0, so scale by 2 * gain,
    // then saturate and extract from bit 1
    int32_t one = 1;
    int32_t g = gain << 1;
    int32_t ah = (int32_t)(acc >> 32) * g;
    int32_t al = 0;
    asm("maccu %0, %1, %2, %3" : "=r" (ah), "=r" (al) : "r" ((uint32_t)acc), "r" (g), "0" (ah), "1" (al));
    asm("lsats %0, %1, %2" : "=r" (ah), "=r" (al) : "r" (one), "0" (ah), "1" (al));
    asm("lextract %0, %1, %2, %3, 32" : "=r" (ah) : "r" (ah), "r" (al), "r" (one));
    return ah;
}

// If you want to undestand any of this better,
// read Richard G. Lyons "Understanding digital signal processing"
// capters 10.1 - 10.7, 10.10 - 10.11



/**
 * @brief Performs VPU-optimised 72 taps polyphase fixed-factor-of-3 downsampling
 * 
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coefs_ff3     Three-phase FIR coefficients array with [3][24] dimensions
 * @param state_ds      Three-phase FIR state array with [3][24] dimensions
 */
static inline void src_ff3_72t_ds(int32_t samp_in[3], int32_t samp_out[1], const int32_t coefs_ff3[3][24], int32_t state_ds[3][24])
{
    int64_t acc = fir_s32_24t(0, state_ds[0], coefs_ff3[0], samp_in[0]);
    acc = fir_s32_24t(acc, state_ds[1], coefs_ff3[1], samp_in[1]);
    acc = fir_s32_24t(acc, state_ds[2], coefs_ff3[2], samp_in[2]);

    samp_out[0] = src_sat_s64_to_s32(acc);
}

/**
 * @brief Performs VPU-optimised 72 taps polyphase fixed-factor-of-3 upsampling
 * 
 * @param samp_in       Value to be upsampled
 * @param samp_out      Upsampled output
 * @param coefs_ff3     Three-phase FIR coefficients array with [3][24] dimensions
 * @param state_us      FIR state array with 24 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_ff3_72t_us(int32_t samp_in[1], int32_t samp_out[3], const int32_t coefs_ff3[3][24], int32_t state_us[24])
{
    // The table is shared with the downsampler, so the x3 upsampling gain is applied here
    samp_out[0] = src_mul_sat_s64_to_s32(fir_s32_24t(0, state_us, coefs_ff3[2], samp_in[0]), 3);
    samp_out[1] = src_mul_sat_s64_to_s32(conv_s32_24t(0, state_us, coefs_ff3[1]), 3);
    samp_out[2] = src_mul_sat_s64_to_s32(conv_s32_24t(0, state_us, coefs_ff3[0]), 3);
}


/**
 * \addtogroup src_ff3_96t_ds src_ff3_96t_ds
 *
 * The public API for using SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase fixed-factor-of-3 downsampling
 * 
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coefs_ff3     Three-phase Q30 FIR coefficients array with [3][32] dimensions,
 *                      e.g. SRC_FF3_FIR_COEFS
 * @param state_ds      Three-phase FIR state array with [3][32] dimensions
 */
static inline void src_ff3_96t_ds(int32_t samp_in[3], int32_t samp_out[1], const int32_t coefs_ff3[3][32], int32_t state_ds[3][32])
{
    int64_t acc = fir_s32_32t(0, state_ds[0], coefs_ff3[0], samp_in[0]);
    acc = fir_s32_32t(acc, state_ds[1], coefs_ff3[1], samp_in[1]);
    acc = fir_s32_32t(acc, state_ds[2], coefs_ff3[2], samp_in[2]);

    samp_out[0] = src_sat_s64_to_s32(acc);
}

/**@}*/ // END: addtogroup src_ff3_96t_ds

/**
 * \addtogroup src_ff3_96t_us src_ff3_96t_us
 *
 * The public API for using SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase fixed-factor-of-3 upsampling
 * 
 * @param samp_in       Value to be upsampled
 * @param samp_out      Upsampled output
 * @param coefs_ff3     Three-phase Q30 FIR coefficients array with [3][32] dimensions,
 *                      e.g. SRC_FF3_FIR_COEFS (the table shared with src_ff3_96t_ds)
 * @param state_us      FIR state array with 32 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_ff3_96t_us(int32_t samp_in[1], int32_t samp_out[3], const int32_t coefs_ff3[3][32], int32_t state_us[32])
{
    // The table is shared with the downsampler, so the x3 upsampling gain is applied here
    samp_out[0] = src_mul_sat_s64_to_s32(fir_s32_32t(0, state_us, coefs_ff3[2], samp_in[0]), 3);
    samp_out[1] = src_mul_sat_s64_to_s32(conv_s32_32t(0, state_us, coefs_ff3[1]), 3);
    samp_out[2] = src_mul_sat_s64_to_s32(conv_s32_32t(0, state_us, coefs_ff3[0]), 3);
}

/**@}*/ // END: addtogroup src_ff3_96t_us


/**
 * \addtogroup src_rat_2_3_96t_ds src_rat_2_3_96t_ds
 *
 * The public API for using SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase rational factor 2/3 downsampling
 * 
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coefs_ds      Two-phase Q30 FIR coefficients array with [2][48] dimensions that
 *                      includes the x2 interpolation gain, e.g. SRC_RAT_FIR_DS_COEFS
 * @param state_ds      FIR state array with 48 elements in it
 */
static inline void src_rat_2_3_96t_ds(int32_t samp_in[3], int32_t samp_out[2], const int32_t coefs_ds[2][48], int32_t state_ds[48])
{
    // coefs_ds carries the x2 interpolation gain
    push_s32_48t(state_ds, samp_in[0]);
    samp_out[0] = src_sat_s64_to_s32(fir_s32_48t(0, state_ds, coefs_ds[0], samp_in[1]));
    samp_out[1] = src_sat_s64_to_s32(fir_s32_48t(0, state_ds, coefs_ds[1], samp_in[2]));
}

/**@}*/ // END: addtogroup src_rat_2_3_96t_ds


/**
 * \addtogroup src_rat_3_2_96t_us src_rat_3_2_96t_us
 *
 * The public API for using SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase rational factor 3/2 upsampling
 * 
 * @param samp_in       Values to be upsampled
 * @param samp_out      Upsampled output
 * @param coefs_us      Three-phase Q30 FIR coefficients array with [3][32] dimensions that
 *                      includes the x3 upsampling gain, e.g. SRC_RAT_FIR_US_COEFS
 * @param state_us      FIR state array with 32 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_rat_3_2_96t_us(int32_t samp_in[2], int32_t samp_out[3], const int32_t coefs_us[3][32], int32_t state_us[32])
{
    // coefs_us carries the x3 upsampling gain
    samp_out[0] = src_sat_s64_to_s32(fir_s32_32t(0, state_us, coefs_us[0], samp_in[0]));
    samp_out[1] = src_sat_s64_to_s32(conv_s32_32t(0, state_us, coefs_us[2]));
    samp_out[2] = src_sat_s64_to_s32(fir_s32_32t(0, state_us, coefs_us[1], samp_in[1]));
}

/**@}*/ // END: addtogroup src_rat_3_2_96t_us

#endif // _SRC_POLY_VPU_H_
