// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#pragma once

#include <stdint.h>

// Scalar kernels (xcore-200 and XS3) return the unshifted sum of the Q30 products,
// VPU kernels (XS3) return it at the sample scale.
#if defined(__XS2A__) || defined(__XS3A__)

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

#endif // __XS2A__ || __XS3A__

// VPU kernels, XS3 only
#if defined(__XS3A__)

/**
 * @brief Performs VPU-optimised convolution for s32 type integers, accumulating into 64 bits
 *
 * The products are accumulated in 8 40-bit VPU lanes, and the 8 lanes are summed
 * exactly and added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef has to have 16 values int32_t in them
 * @note Both samples and coef have to be word aligned
 * @note Lanes 0 - 6 (products i and i + 8 for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t conv_s32_16t(int64_t acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_16t(). The result is added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 16 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note Lanes 0 - 6 (products i and i + 8 for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t fir_s32_16t(int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp);

/**
 * @brief Performs VPU-optimised convolution for s32 type integers, accumulating into 64 bits
 *
 * The products are accumulated in 8 40-bit VPU lanes, and the 8 lanes are summed
 * exactly and added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef has to have 24 values int32_t in them
 * @note Both samples and coef have to be word aligned
 * @note Lanes 0 - 6 (products i, i + 8, ... for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t conv_s32_24t(int64_t acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_24t(). The result is added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 24 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note Lanes 0 - 6 (products i, i + 8, ... for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t fir_s32_24t(int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp);

/**
 * @brief Performs VPU-optimised convolution for s32 type integers, accumulating into 64 bits
 *
 * The products are accumulated in 8 40-bit VPU lanes, and the 8 lanes are summed
 * exactly and added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef has to have 32 values int32_t in them
 * @note Both samples and coef have to be word aligned
 * @note Lanes 0 - 6 (products i, i + 8, ... for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t conv_s32_32t(int64_t acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_32t(). The result is added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 32 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note Lanes 0 - 6 (products i, i + 8, ... for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t fir_s32_32t(int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp);

/**
 * @brief Performs VPU-optimised ring buffer shift for s32 type integers
 *
 * @param state     State that keeps previous samples
 * @param new_samp  New sample to put in the state
 * @note state has to have 24 int32_t values in it
 * @note state has to be word aligned
 */
void push_s32_24t(int32_t * state, int32_t new_samp);

/**
 * @brief Perforns VPU-optimised ring buffer shift for s32 type integers
 * 
 * @param state     State that keep previous samples
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 48 values int32_t in them
 * @note Both state and coef have to be 8 bit aligned
 */
void push_s32_48t(int32_t * state, int32_t new_samp);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then convolves it with coef. The result is added to acc.
 *
 * @param acc       64-bit accumulator to add the result to
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 48 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note Lanes 0 - 6 (products i, i + 8, ... for i < 7) must not exceed the int32_t range
 * @return          acc + result
 */
int64_t fir_s32_48t(int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp);

#endif // __XS3A__
