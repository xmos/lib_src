// Copyright 2017-2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#if defined(__XS2A__) || defined(__XS3A__)

.section  .dp.data,"awd",@progbits
.text

#define STACKWORDS 4

#define sum_l  r0
#define sum_h  r1
#define data   r2
#define coefs  r3

#define c0     r4
#define c1     r5
#define d0     r6
#define d1     r7

#define s      r11

// Shift the delay line up by one sample while accumulating, s carries the sample
// that moves into data[2N]
#define EVEN_STEP(N) \
  ldd c1, c0, coefs[N];\
  maccs sum_h, sum_l, c0, s;\
  ldd d1, d0, data[N];\
  maccs sum_h, sum_l, c1, d0;\
  std d0, s, data[N];

#define ODD_STEP(N) \
  ldd c1, c0, coefs[N];\
  maccs sum_h, sum_l, c0, d1;\
  ldd s, d0, data[N];\
  maccs sum_h, sum_l, c1, d0;\
  std d0, d1, data[N];

.cc_top fir_s32_24t_cpu.function
.globl  fir_s32_24t_cpu
.align  8
.type fir_s32_24t_cpu,@function
.issue_mode dual
fir_s32_24t_cpu: // (int64_t acc, int32_t * state, const int32_t * coef, int32_t new_samp) -> int64_t
  DUALENTSP_lu6 STACKWORDS

  std r4, r5, sp[0]
  std r6, r7, sp[1]

  ldw s, sp[STACKWORDS+1]   // new_samp, the 5th argument word is passed on the stack

  EVEN_STEP(0);
  ODD_STEP(1);
  EVEN_STEP(2);
  ODD_STEP(3);
  EVEN_STEP(4);
  ODD_STEP(5);
  EVEN_STEP(6);
  ODD_STEP(7);
  EVEN_STEP(8);
  ODD_STEP(9);
  EVEN_STEP(10);
  ODD_STEP(11);

  ldd r4, r5, sp[0]
  ldd r6, r7, sp[1]
  retsp STACKWORDS
.fir_s32_24t_cpu_tmp:
  .size fir_s32_24t_cpu, .fir_s32_24t_cpu_tmp-fir_s32_24t_cpu
  .align  4
  .cc_bottom fir_s32_24t_cpu.function

  .set  fir_s32_24t_cpu.nstackwords, STACKWORDS
  .globl  fir_s32_24t_cpu.nstackwords
  .set  fir_s32_24t_cpu.maxcores,1
  .globl  fir_s32_24t_cpu.maxcores
  .set  fir_s32_24t_cpu.maxtimers,0
  .globl  fir_s32_24t_cpu.maxtimers
  .set  fir_s32_24t_cpu.maxchanends,0
  .globl  fir_s32_24t_cpu.maxchanends

#endif // defined(__XS2A__) || defined(__XS3A__)
