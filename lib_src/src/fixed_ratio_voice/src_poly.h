// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#pragma once

// Fixed ratio voice SRC. SRC_USE_VPU (src_conf_default.h) selects the src_ds_3_72t/src_us_3_72t
// implementation, the other functions are VPU only and are declared on XS3.

#include <stdint.h>

#if defined(__XS2A__) || defined(__XS3A__) || defined(__DOXYGEN__)

#include "src_conf_default.h"
#include "src_low_level.h"
#include "coeffs_src_3_72t.h"
#include "coeffs_src_3_96t.h"
#include "coeffs_src_3_2_96t.h"
#include "coeffs_src_3_2_48t.h"

#if defined(__XS3A__)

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

#endif // __XS3A__

/**
 * @brief Rounds a 64-bit accumulator of Q30 products to nearest and saturates it to int32_t
 *
 * @param acc   64-bit accumulator of Q30 products, acc + 2^29 must fit in 64 bits
 * @return      (acc + 2^29) >> 30 saturated to the int32_t range
 */
static inline int32_t src_round_sat_q30_s64_to_s32(int64_t acc)
{
    int32_t ah = (int32_t)(acc >> 32);
    int32_t al = (int32_t)acc;
    const int32_t half = 1 << 29;
    const int32_t one = 1;
    const int32_t q = 30;
    asm("maccs %0, %1, %2, %3" : "=r" (ah), "=r" (al) : "r" (half), "r" (one), "0" (ah), "1" (al));
    asm("lsats %0, %1, %2" : "=r" (ah), "=r" (al) : "r" (q), "0" (ah), "1" (al));
    asm("lextract %0, %1, %2, %3, 32" : "=r" (ah) : "r" (ah), "r" (al), "r" (q));
    return ah;
}

// If you want to undestand any of this better,
// read Richard G. Lyons "Understanding digital signal processing"
// capters 10.1 - 10.7, 10.10 - 10.11

/**
 * \addtogroup src_3_72t src_3_72t
 *
 * 72 tap fixed factor of 3 voice SRC.
 * @{
 */

/**
 * @brief Performs 72 taps polyphase fixed-factor-of-3 downsampling
 *
 * Uses the VPU if SRC_USE_VPU is set, the scalar unit otherwise. The output is saturated.
 *
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][24] dimensions,
 *                      for example ``coeffs_src_ds_3_72t``
 * @param state_ds      Three-phase FIR state array with [3][24] dimensions, zeroed before first use
 * @note coeffs and state_ds have to be double word (8 byte) aligned
 */
static inline void src_ds_3_72t(int32_t samp_in[3], int32_t samp_out[1], const int32_t coeffs[3][24], int32_t state_ds[3][24])
{
#if SRC_USE_VPU
    int64_t acc = fir_s32_24t(0, state_ds[0], coeffs[0], samp_in[0]);
    acc = fir_s32_24t(acc, state_ds[1], coeffs[1], samp_in[1]);
    acc = fir_s32_24t(acc, state_ds[2], coeffs[2], samp_in[2]);

    samp_out[0] = src_sat_s64_to_s32(acc);
#else
    int64_t acc = fir_s32_24t_cpu(0, state_ds[0], coeffs[0], samp_in[0]);
    acc = fir_s32_24t_cpu(acc, state_ds[1], coeffs[1], samp_in[1]);
    acc = fir_s32_24t_cpu(acc, state_ds[2], coeffs[2], samp_in[2]);

    samp_out[0] = src_round_sat_q30_s64_to_s32(acc);
#endif
}

/**
 * @brief Performs 72 taps polyphase fixed-factor-of-3 upsampling
 *
 * Uses the VPU if SRC_USE_VPU is set, the scalar unit otherwise. The output is saturated.
 *
 * @param samp_in       Value to be upsampled
 * @param samp_out      Upsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][24] dimensions that
 *                      includes the x3 upsampling gain, for example ``coeffs_src_us_3_72t``
 * @param state_us      FIR state array with 24 elements in it, zeroed before first use
 * @note coeffs and state_us have to be double word (8 byte) aligned
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_us_3_72t(int32_t samp_in[1], int32_t samp_out[3], const int32_t coeffs[3][24], int32_t state_us[24])
{
    // coeffs carries the x3 upsampling gain
#if SRC_USE_VPU
    samp_out[0] = src_sat_s64_to_s32(fir_s32_24t(0, state_us, coeffs[2], samp_in[0]));
    samp_out[1] = src_sat_s64_to_s32(conv_s32_24t(0, state_us, coeffs[1]));
    samp_out[2] = src_sat_s64_to_s32(conv_s32_24t(0, state_us, coeffs[0]));
#else
    samp_out[0] = src_round_sat_q30_s64_to_s32(fir_s32_24t_cpu(0, state_us, coeffs[2], samp_in[0]));
    samp_out[1] = src_round_sat_q30_s64_to_s32(conv_s32_24t_cpu(0, state_us, coeffs[1]));
    samp_out[2] = src_round_sat_q30_s64_to_s32(conv_s32_24t_cpu(0, state_us, coeffs[0]));
#endif
}

/**@}*/ // END: addtogroup src_3_72t

#if defined(__XS3A__) || defined(__DOXYGEN__)

/**
 * \addtogroup src_3_96t src_3_96t
 *
 * 96 tap fixed factor of 3 voice SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase fixed-factor-of-3 downsampling
 *
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][32] dimensions,
 *                      for example ``coeffs_src_ds_3_96t``
 * @param state_ds      Three-phase FIR state array with [3][32] dimensions
 */
static inline void src_ds_3_96t(int32_t samp_in[3], int32_t samp_out[1], const int32_t coeffs[3][32], int32_t state_ds[3][32])
{
    int64_t acc = fir_s32_32t(0, state_ds[0], coeffs[0], samp_in[0]);
    acc = fir_s32_32t(acc, state_ds[1], coeffs[1], samp_in[1]);
    acc = fir_s32_32t(acc, state_ds[2], coeffs[2], samp_in[2]);

    samp_out[0] = src_sat_s64_to_s32(acc);
}

/**
 * @brief Performs VPU-optimised 96 taps polyphase fixed-factor-of-3 upsampling
 *
 * @param samp_in       Value to be upsampled
 * @param samp_out      Upsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][32] dimensions that
 *                      includes the x3 upsampling gain, for example ``coeffs_src_us_3_96t``
 * @param state_us      FIR state array with 32 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_us_3_96t(int32_t samp_in[1], int32_t samp_out[3], const int32_t coeffs[3][32], int32_t state_us[32])
{
    // coeffs carries the x3 upsampling gain
    samp_out[0] = src_sat_s64_to_s32(fir_s32_32t(0, state_us, coeffs[2], samp_in[0]));
    samp_out[1] = src_sat_s64_to_s32(conv_s32_32t(0, state_us, coeffs[1]));
    samp_out[2] = src_sat_s64_to_s32(conv_s32_32t(0, state_us, coeffs[0]));
}

/**@}*/ // END: addtogroup src_3_96t


/**
 * \addtogroup src_3_2_96t src_3_2_96t
 *
 * 96 tap fixed factor of 3/2 voice SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 96 taps polyphase rational factor 2/3 downsampling
 *
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coeffs        Two-phase Q30 FIR coefficients array with [2][48] dimensions that
 *                      includes the x2 interpolation gain, for example ``coeffs_src_ds_2_3_96t``
 * @param state_ds      FIR state array with 48 elements in it
 */
static inline void src_ds_2_3_96t(int32_t samp_in[3], int32_t samp_out[2], const int32_t coeffs[2][48], int32_t state_ds[48])
{
    // coeffs carries the x2 interpolation gain
    push_s32_48t(state_ds, samp_in[0]);
    samp_out[0] = src_sat_s64_to_s32(fir_s32_48t(0, state_ds, coeffs[0], samp_in[1]));
    samp_out[1] = src_sat_s64_to_s32(fir_s32_48t(0, state_ds, coeffs[1], samp_in[2]));
}

/**
 * @brief Performs VPU-optimised 96 taps polyphase rational factor 3/2 upsampling
 *
 * @param samp_in       Values to be upsampled
 * @param samp_out      Upsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][32] dimensions that
 *                      includes the x3 upsampling gain, for example ``coeffs_src_us_3_2_96t``
 * @param state_us      FIR state array with 32 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_us_3_2_96t(int32_t samp_in[2], int32_t samp_out[3], const int32_t coeffs[3][32], int32_t state_us[32])
{
    // coeffs carries the x3 upsampling gain
    samp_out[0] = src_sat_s64_to_s32(fir_s32_32t(0, state_us, coeffs[0], samp_in[0]));
    samp_out[1] = src_sat_s64_to_s32(conv_s32_32t(0, state_us, coeffs[2]));
    samp_out[2] = src_sat_s64_to_s32(fir_s32_32t(0, state_us, coeffs[1], samp_in[1]));
}

/**@}*/ // END: addtogroup src_3_2_96t


/**
 * \addtogroup src_3_2_48t src_3_2_48t
 *
 * 48 tap fixed factor of 3/2 voice SRC.
 * @{
 */

/**
 * @brief Performs VPU-optimised 48 taps polyphase rational factor 2/3 downsampling
 *
 * @param samp_in       Values to be downsampled
 * @param samp_out      Downsampled output
 * @param coeffs        Two-phase Q30 FIR coefficients array with [2][24] dimensions that
 *                      includes the x2 interpolation gain, for example ``coeffs_src_ds_2_3_48t``
 * @param state_ds      FIR state array with 24 elements in it
 */
static inline void src_ds_2_3_48t(int32_t samp_in[3], int32_t samp_out[2], const int32_t coeffs[2][24], int32_t state_ds[24])
{
    // coeffs carries the x2 interpolation gain
    push_s32_24t(state_ds, samp_in[0]);
    samp_out[0] = src_sat_s64_to_s32(fir_s32_24t(0, state_ds, coeffs[0], samp_in[1]));
    samp_out[1] = src_sat_s64_to_s32(fir_s32_24t(0, state_ds, coeffs[1], samp_in[2]));
}

/**
 * @brief Performs VPU-optimised 48 taps polyphase rational factor 3/2 upsampling
 *
 * @param samp_in       Values to be upsampled
 * @param samp_out      Upsampled output
 * @param coeffs        Three-phase Q30 FIR coefficients array with [3][16] dimensions that
 *                      includes the x3 upsampling gain, for example ``coeffs_src_us_3_2_48t``
 * @param state_us      FIR state array with 16 elements in it
 * @note samp_in and samp_out have to be different memory locations
 */
static inline void src_us_3_2_48t(int32_t samp_in[2], int32_t samp_out[3], const int32_t coeffs[3][16], int32_t state_us[16])
{
    // coeffs carries the x3 upsampling gain
    samp_out[0] = src_sat_s64_to_s32(fir_s32_16t(0, state_us, coeffs[0], samp_in[0]));
    samp_out[1] = src_sat_s64_to_s32(conv_s32_16t(0, state_us, coeffs[2]));
    samp_out[2] = src_sat_s64_to_s32(fir_s32_16t(0, state_us, coeffs[1], samp_in[1]));
}

/**@}*/ // END: addtogroup src_3_2_48t

#endif // __XS3A__

#endif // __XS2A__ || __XS3A__
