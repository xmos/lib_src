// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#if defined(__XS3A__)

#define FUNCTION_NAME fir_s32_48t

// sp[0, 1]   saved r4, r5
// sp[2 - 10] tmp vector: vR is stored at sp[2], vD at sp[3], so the 40 bit
//            result is read back with a single ldd. sp[11] is padding.
#define NSTACKWORDS     (12)
#define STACK_VEC_TMP   (2)

#define acc             r0
#define state           r1
#define coef            r2
#define new_samp        r3
#define _32             r4
#define buff            r5

.text
.issue_mode dual
.globl FUNCTION_NAME;
.type FUNCTION_NAME,@function
.align 16
.cc_top FUNCTION_NAME.function,FUNCTION_NAME

FUNCTION_NAME: // (int64_t * acc, int32_t * state, const int32_t * coef, int32_t new_samp)
        dualentsp NSTACKWORDS
        std r4, r5, sp[0]

        // Setting up the vpu and a poiter to the state[39]
    {   ldc r11, 0                      ;   ldc _32, 32                     }
    {   ldc buff, 39                    ;   vsetc r11                       }
        ldaw r11, state[buff]   // r11 -> st[39 - 47]

        // Shift the state up by one sample
    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[40 - 48] // vR has st[39 - 47]
    {   sub r11, r11, _32               ;   vstr buff[0]                    } // r11  -> st[31 - 39] // buff has vR

    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[32 - 40] // vR has st[31 - 39]
    {   sub r11, r11, _32               ;   vstr buff[0]                    } // r11  -> st[23 - 31] // buff has vR

    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[24 - 32] // vR has st[23 - 31]
    {   sub r11, r11, _32               ;   vstr buff[0]                    } // r11  -> st[15 - 23] // buff has vR

    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[16 - 24] // vR has st[15 - 23]
    {   sub r11, r11, _32               ;   vstr buff[0]                    } // r11  -> st[7  - 15] // buff has vR

    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[8  - 16] // vR has st[7  - 15]
    {   sub r11, r11, _32               ;   vstr buff[0]                    } // r11  -> st[-1 -  7] // buff has vR

    {   add buff, r11, 4                ;   vldr r11[0]                     } // buff -> st[0  -  8] // vR has st[-1 -  7]
    {                                   ;   vstr buff[0]                    } // buff has vR

    {   ldaw buff, sp[STACK_VEC_TMP]    ;   vclrdr                          } // buff -> tmp vector
    {                                   ;   stw new_samp, state[0]          } // put new_samp in state[0]

        // Element-wise macc into 8 40 bit accumulators: lane i gets taps i, i+8, i+16, i+24, i+32, i+40
    {                                   ;   vldc state[0]                   }
    {   add state, state, _32           ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc state[0]                   }
    {   add state, state, _32           ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc state[0]                   }
    {   add state, state, _32           ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc state[0]                   }
    {   add state, state, _32           ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc state[0]                   }
    {   add state, state, _32           ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc state[0]                   }
    {                                   ;   vlmacc coef[0]                  }

        // Saturate the 40 bit lanes to 32 bit, then sum them into a single
        // 40 bit accumulator by vlmaccr against a vector of q30 ones
        ldaw r11, cp[src_vpu_sat_sum_consts]
    {                                   ;   vlsat r11[0]                    } // vR = sat32(acc[0 - 7])
    {   add r11, r11, _32               ;   vstr buff[0]                    }
    {                                   ;   vldc r11[0]                     } // vC = q30 ones
    {                                   ;   vclrdr                          }
    {   add r2, buff, 4                 ;   vlmaccr buff[0]                 } // acc[0] = sum(lanes)
    {                                   ;   vstr buff[0]                    } // tmp[0] = vR[0]
    {                                   ;   vstd r2[0]                      } // tmp[1] = vD[0]

        // *acc += (int64_t)(vD[0] : vR[0]), vD[0] already holds the sign-extended high word
        ldd r3, r2, sp[STACK_VEC_TMP / 2]   // r3 = vD[0], r2 = vR[0]
        ldd r11, r1, acc[0]                 // r11 = acc hi, r1 = acc lo
        // ladd only uses bit 0 of the carry-in operand, and acc is 8-byte aligned
        // (required by ldd), so acc doubles as a zero carry-in
        ladd r2, r1, r1, r2, acc            // r2 = carry
        ladd r2, r3, r3, r11, r2
        std r3, r1, acc[0]
        ldd r4, r5, sp[0]
        retsp NSTACKWORDS

.cc_bottom FUNCTION_NAME.function;
.set FUNCTION_NAME.nstackwords,NSTACKWORDS;     .global FUNCTION_NAME.nstackwords;
.set FUNCTION_NAME.maxcores,1;                  .global FUNCTION_NAME.maxcores;
.set FUNCTION_NAME.maxtimers,0;                 .global FUNCTION_NAME.maxtimers;
.set FUNCTION_NAME.maxchanends,0;               .global FUNCTION_NAME.maxchanends;

#undef FUNCTION_NAME
#endif
