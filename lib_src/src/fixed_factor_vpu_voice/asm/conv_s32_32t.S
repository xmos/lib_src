// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#if defined(__XS3A__)

#define FUNCTION_NAME conv_s32_32t

// sp[0 - 8] tmp vector: vR is stored at sp[0], vD at sp[1], so the 40 bit
//           result is read back with a single ldd. sp[9] is padding.
#define NSTACKWORDS     (10)

#define acc             r0
#define samples         r1
#define coef            r2
#define _32             r3

.text
.issue_mode dual
.globl FUNCTION_NAME;
.type FUNCTION_NAME,@function
.align 16
.cc_top FUNCTION_NAME.function,FUNCTION_NAME

FUNCTION_NAME: // (int64_t * acc, const int32_t * samples, const int32_t * coef)
        dualentsp NSTACKWORDS

        // r4 - r10 are not used here

    {   ldc r11, 0                      ;   ldc _32, 32                     }
    {                                   ;   vsetc r11                       }
    {                                   ;   vclrdr                          }

        // Element-wise macc into 8 40 bit accumulators: lane i gets taps i, i+8, i+16, i+24
    {                                   ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {                                   ;   vlmacc coef[0]                  }

        // Saturate the 40 bit lanes to 32 bit, then sum them into a single
        // 40 bit accumulator by vlmaccr against a vector of q30 ones
        ldaw r11, cp[src_vpu_sat_sum_consts]
    {   ldaw r1, sp[0]                  ;   vlsat r11[0]                    } // vR = sat32(acc[0 - 7]) // r1 -> tmp vector
    {   add r11, r11, _32               ;   vstr r1[0]                      }
    {                                   ;   vldc r11[0]                     } // vC = q30 ones
    {                                   ;   vclrdr                          }
    {   add r2, r1, 4                   ;   vlmaccr r1[0]                   } // acc[0] = sum(lanes)
    {                                   ;   vstr r1[0]                      } // tmp[0] = vR[0]
    {                                   ;   vstd r2[0]                      } // tmp[1] = vD[0]

        // *acc += (int64_t)(vD[0] : vR[0]), vD[0] already holds the sign-extended high word
        ldd r3, r2, sp[0]                   // r3 = vD[0], r2 = vR[0]
        ldd r11, r1, acc[0]                 // r11 = acc hi, r1 = acc lo
        // ladd only uses bit 0 of the carry-in operand, and acc is 8-byte aligned
        // (required by ldd), so acc doubles as a zero carry-in
        ladd r2, r1, r1, r2, acc            // r2 = carry
        ladd r2, r3, r3, r11, r2
        std r3, r1, acc[0]
        retsp NSTACKWORDS

.cc_bottom FUNCTION_NAME.function;
.set FUNCTION_NAME.nstackwords,NSTACKWORDS;     .global FUNCTION_NAME.nstackwords;
.set FUNCTION_NAME.maxcores,1;                  .global FUNCTION_NAME.maxcores;
.set FUNCTION_NAME.maxtimers,0;                 .global FUNCTION_NAME.maxtimers;
.set FUNCTION_NAME.maxchanends,0;               .global FUNCTION_NAME.maxchanends;

#undef FUNCTION_NAME
#endif
