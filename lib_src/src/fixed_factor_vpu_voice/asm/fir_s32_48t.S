// Copyright 2023-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#if defined(__XS3A__)

#define FUNCTION_NAME fir_s32_48t

// sp[0]      saved r4
// sp[2 - 10] tmp vector: vR is stored at sp[2], vD at sp[3], so the 40 bit
//            result is read back with a single ldd. sp[1] and sp[11] are padding.
#define NSTACKWORDS     (12)
#define STACK_VEC_TMP   (2)
#define STACK_NEW_SAMP  (NSTACKWORDS + 1)   // the 5th argument word is passed on the stack

#define acc_lo          r0
#define acc_hi          r1
#define buff            r2
#define coef            r3
#define _32             r4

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

FUNCTION_NAME: // (int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp) -> int64_t
        dualentsp NSTACKWORDS

        // Setting up the vpu and a poiter to the state[39], r11 is the state pointer from here on
    {   ldc r11, 0                      ;   stw r4, sp[0]                   }
    {   ldc _32, 32                     ;   vsetc r11                       }
    {   ldc r11, 39                     ;                                   }
        ldaw r11, r2[r11]       // r2 = state // r11 -> st[39 - 47]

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

    {   add r11, r11, 4                 ;   vclrdr                          } // r11 -> st[0]
    {                                   ;   ldw r2, sp[STACK_NEW_SAMP]      } // r2 = new_samp
    {                                   ;   stw r2, r11[0]                  } // put new_samp in state[0]

        // Element-wise macc into 8 40 bit accumulators: lane i gets taps i, i+8, i+16, i+24, i+32, i+40
    {                                   ;   vldc r11[0]                     }
    {   add r11, r11, _32               ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc r11[0]                     }
    {   add r11, r11, _32               ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc r11[0]                     }
    {   add r11, r11, _32               ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc r11[0]                     }
    {   add r11, r11, _32               ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc r11[0]                     }
    {   add r11, r11, _32               ;   vlmacc coef[0]                  }

    {   add coef, coef, _32             ;   vldc r11[0]                     }
    {   ldaw buff, sp[STACK_VEC_TMP]    ;   vlmacc coef[0]                  }

        // Sum the 8 lanes into a single 40 bit accumulator by vlmaccr against a vector of q30 ones.
        // Lanes 0 - 6 go through memory, so they have to fit in 32 bits (the coefficients are designed
        // for that), lane 7 stays in acc[7] at its full 40 bits, hence the 0 at the end of the ones.
    {   ldap r11, .Lones                ;   vstr buff[0]                    } // tmp = vR = lanes
    {   add r3, buff, 4                 ;   vldc r11[0]                     } // vC = q30 ones, 0 in lane 7
    {   ldc r11, 0                      ;   vlmaccr buff[0]                 } // acc[0] = acc[7] + sum(lanes 0 - 6) // r11 = 0, the ladd carry-in
    {                                   ;   vstr buff[0]                    } // tmp[0] = vR[0]
    {                                   ;   vstd r3[0]                      } // tmp[1] = vD[0]
        ldd r3, r2, sp[STACK_VEC_TMP / 2]   // r3 = vD[0], r2 = vR[0]
        // acc += (int64_t)(vD[0] : vR[0]), vD[0] already holds the sign-extended high word
        ladd r11, acc_lo, acc_lo, r2, r11   // r11 = carry
        ladd r11, acc_hi, acc_hi, r3, r11
        ldw r4, sp[0]
        retsp NSTACKWORDS

.cc_bottom FUNCTION_NAME.function;
.set FUNCTION_NAME.nstackwords,NSTACKWORDS;     .global FUNCTION_NAME.nstackwords;
.set FUNCTION_NAME.maxcores,1;                  .global FUNCTION_NAME.maxcores;
.set FUNCTION_NAME.maxtimers,0;                 .global FUNCTION_NAME.maxtimers;
.set FUNCTION_NAME.maxchanends,0;               .global FUNCTION_NAME.maxchanends;

#undef FUNCTION_NAME
#endif
