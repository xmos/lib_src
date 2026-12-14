// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#ifndef _SRC_FF3V_LOW_LEVEL_H_
#define _SRC_FF3V_LOW_LEVEL_H_

#include <stdint.h>

// Scalar (XS2 and XS3) counterparts of fir_s32_24t() and conv_s32_24t() in src_low_level.h.
// They take the same arguments and use the same state layout (state[0] is the newest sample),
// but accumulate the full 64-bit Q30 products with maccs, so the result is not shifted.

/**
 * @brief Performs scalar convolution for s32 type integers, accumulating into 64 bits
 *
 * @param acc       64-bit accumulator to add the result to
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef have to have 24 int32_t values in them
 * @note Both samples and coef have to be double word (8 byte) aligned
 * @return          acc + sum(samples[i] * coef[i]), the products are not shifted
 */
int64_t conv_s32_24t_cpu(int64_t acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs scalar FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_24t_cpu().
 *
 * @param acc       64-bit accumulator to add the result to
 * @param state     State that keeps previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef have to have 24 int32_t values in them
 * @note Both state and coef have to be double word (8 byte) aligned
 * @return          acc + sum(state[i] * coef[i]), the products are not shifted
 */
int64_t fir_s32_24t_cpu(int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp);

#endif // _SRC_FF3V_LOW_LEVEL_H_
