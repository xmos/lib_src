// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#ifndef _SRC_LOW_LEVEL_H_
#define _SRC_LOW_LEVEL_H_

#include <stdint.h>

/**
 * @brief Performs VPU-optimised convolution for s32 type integers, accumulating into 64 bits
 *
 * The products are accumulated in 8 40-bit VPU lanes, each lane is saturated
 * to 32 bits, and the 8 lanes are summed exactly and added to *acc.
 *
 * @param acc       64-bit accumulator, the result is added to it
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef has to have 24 values int32_t in them
 * @note Both samples and coef have to be word aligned
 * @note acc has to be 8 byte aligned
 */
void conv_s32_24t(int64_t * acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_24t(). The result is added to *acc.
 *
 * @param acc       64-bit accumulator, the result is added to it
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 24 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note acc has to be 8 byte aligned
 */
void fir_s32_24t(int64_t * acc, int32_t * state, const int32_t * coef, int32_t new_samp);

/**
 * @brief Performs VPU-optimised convolution for s32 type integers, accumulating into 64 bits
 *
 * The products are accumulated in 8 40-bit VPU lanes, each lane is saturated
 * to 32 bits, and the 8 lanes are summed exactly and added to *acc.
 *
 * @param acc       64-bit accumulator, the result is added to it
 * @param samples   Samples array
 * @param coef      FIR coefficients array
 * @note Both samples and coef has to have 32 values int32_t in them
 * @note Both samples and coef have to be word aligned
 * @note acc has to be 8 byte aligned
 */
void conv_s32_32t(int64_t * acc, const int32_t * samples, const int32_t * coef);

/**
 * @brief Performs VPU-optimised FIR filtering for s32 type integers, accumulating into 64 bits
 *
 * Shifts new_samp into the state, then behaves as conv_s32_32t(). The result is added to *acc.
 *
 * @param acc       64-bit accumulator, the result is added to it
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 32 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note acc has to be 8 byte aligned
 */
void fir_s32_32t(int64_t * acc, int32_t * state, const int32_t * coef, int32_t new_samp);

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
 * Shifts new_samp into the state, then convolves it with coef. The result is added to *acc.
 *
 * @param acc       64-bit accumulator, the result is added to it
 * @param state     State that keep previous samples
 * @param coef      FIR coefficients array
 * @param new_samp  New sample to put in the state
 * @note Both state and coef has to have 48 values int32_t in them
 * @note Both state and coef have to be word aligned
 * @note acc has to be 8 byte aligned
 */
void fir_s32_48t(int64_t * acc, int32_t * state, const int32_t * coef, int32_t new_samp);

#endif // _SRC_LOW_LEVEL_H_
