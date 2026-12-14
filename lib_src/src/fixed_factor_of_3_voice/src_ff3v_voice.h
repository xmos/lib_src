// Copyright 2016-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#ifndef _SRC_FF3V_VOICE_H_
#define _SRC_FF3V_VOICE_H_

#include <stdint.h>
#include "src_ff3v_low_level.h"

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

/** This function performs the first two iterations of the downsampling process
 *
 *  \param      sum      Partially accumulated value returned during previous cycle
 *  \param      data     Data delay line
 *  \param      coefs    FIR filter coefficients, a phase of ``src_ff3v_fir_coefs``
 *  \param      sample   The newest sample
 *  \returns    Partially accumulated value, passed as ``sum`` parameter next cycle
 */
static inline int64_t src_ds3_voice_add_sample(int64_t sum, int32_t data[],
                                               const int32_t coefs[], int32_t sample)
{
    return fir_s32_24t_cpu(sum, data, coefs, sample);
}

/** This function performs the final iteration of the downsampling process
 *
 *  \param      sum      Partially accumulated value returned during previous cycle
 *  \param      data     Data delay line
 *  \param      coefs    FIR filter coefficients, a phase of ``src_ff3v_fir_coefs``
 *  \param      sample   The newest sample
 *  \returns    The decimated sample
 */
static inline int64_t src_ds3_voice_add_final_sample(int64_t sum, int32_t data[],
                                                     const int32_t coefs[], int32_t sample)
{
    sum = fir_s32_24t_cpu(sum, data, coefs, sample);
    // The sample is returned in the low word, the high word is 0
    return (uint32_t)src_round_sat_q30_s64_to_s32(sum);
}

/** This function performs the initial iteration of the upsampling process
 *
 *  \param      data     Data delay line
 *  \param      coefs    FIR filter coefficients, a phase of ``src_ff3v_fir_coefs``
 *  \param      sample   The newest sample
 *  \returns    A decimated sample
 */
static inline int32_t src_us3_voice_input_sample(int32_t data[], const int32_t coefs[],
                                                 int32_t sample)
{
    // x3 is the upsampling gain
    return src_round_sat_q30_s64_to_s32(3 * fir_s32_24t_cpu(0, data, coefs, sample));
}

/** This function performs the final two iterations of the upsampling process
 *
 *  \param      data     Data delay line
 *  \param      coefs    FIR filter coefficients, a phase of ``src_ff3v_fir_coefs``
 *  \returns    A decimated sample
 */
static inline int32_t src_us3_voice_get_next_sample(int32_t data[], const int32_t coefs[])
{
    return src_round_sat_q30_s64_to_s32(3 * conv_s32_24t_cpu(0, data, coefs));
}

#endif // _SRC_FF3V_VOICE_H_
