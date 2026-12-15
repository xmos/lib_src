// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#if defined(__XS3A__)

#define FUNCTION_NAME conv_s32_32t

// sp[0 - 8] tmp vector: vR is stored at sp[0], vD at sp[1], so the 40 bit
//           result is read back with a single ldd. sp[9] is padding.
#define NSTACKWORDS     (10)

#define acc_lo          r0
#define acc_hi          r1
#define samples         r2
#define coef            r3
#define _32             r11

.text
.issue_mode dual
.globl FUNCTION_NAME;
.type FUNCTION_NAME,@function
.align 16
.cc_top FUNCTION_NAME.function,FUNCTION_NAME

        // q30 ones for the final reduction, the last lane is 0 as it is already in acc[7]
.Lones:
.word 0x40000000, 0x40000000, 0x40000000, 0x40000000
.word 0x40000000, 0x40000000, 0x40000000, 0x00000000

FUNCTION_NAME: // (int64_t acc, const int32_t * samples, const int32_t * coef) -> int64_t
        dualentsp NSTACKWORDS

        // r4 - r10 are not used here

    {   ldc r11, 0                      ;   vclrdr                          }
    {                                   ;   vsetc r11                       }

        // Element-wise macc into 8 40 bit accumulators: lane i gets taps i, i+8, i+16, i+24
    {   ldc _32, 32                     ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {   add samples, samples, _32       ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc samples[0]                 }
    {   ldaw r2, sp[0]                  ;   vlmacc coef[0]                  }

        // Sum the 8 lanes into a single 40 bit accumulator by vlmaccr against a vector of q30 ones.
        // Lanes 0 - 6 go through memory, so they have to fit in 32 bits (the coefficients are designed
        // for that), lane 7 stays in acc[7] at its full 40 bits, hence the 0 at the end of the ones.
    {   ldap r11, .Lones                ;   vstr r2[0]                      } // tmp = vR = lanes
    {   add r3, r2, 4                   ;   vldc r11[0]                     } // vC = q30 ones, 0 in lane 7
    {   ldc r11, 0                      ;   vlmaccr r2[0]                   } // acc[0] = acc[7] + sum(lanes 0 - 6) // r11 = 0, the ladd carry-in
    {                                   ;   vstr r2[0]                      } // tmp[0] = vR[0]
    {                                   ;   vstd r3[0]                      } // tmp[1] = vD[0]
        ldd r3, r2, sp[0]                   // r3 = vD[0], r2 = vR[0]
        // acc += (int64_t)(vD[0] : vR[0]), vD[0] already holds the sign-extended high word
        ladd r11, acc_lo, acc_lo, r2, r11   // r11 = carry
        ladd r11, acc_hi, acc_hi, r3, r11
        retsp NSTACKWORDS

.cc_bottom FUNCTION_NAME.function;
.set FUNCTION_NAME.nstackwords,NSTACKWORDS;     .global FUNCTION_NAME.nstackwords;
.set FUNCTION_NAME.maxcores,1;                  .global FUNCTION_NAME.maxcores;
.set FUNCTION_NAME.maxtimers,0;                 .global FUNCTION_NAME.maxtimers;
.set FUNCTION_NAME.maxchanends,0;               .global FUNCTION_NAME.maxchanends;

#undef FUNCTION_NAME
#endif
