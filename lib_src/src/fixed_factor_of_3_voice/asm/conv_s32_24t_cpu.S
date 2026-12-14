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

#define TWO_TAPS_NO_STORE(N) \
  ldd c1, c0, coefs[N];\
  ldd d1, d0, data[N];\
  maccs sum_h, sum_l, c0, d0;\
  maccs sum_h, sum_l, c1, d1;

.cc_top conv_s32_24t_cpu.function
.globl  conv_s32_24t_cpu
.align  8
.type conv_s32_24t_cpu,@function
.issue_mode dual
conv_s32_24t_cpu: // (int64_t acc, const int32_t * samples, const int32_t * coef) -> int64_t
  DUALENTSP_lu6 STACKWORDS

  std r4, r5, sp[0]
  std r6, r7, sp[1]

  TWO_TAPS_NO_STORE(0)
  TWO_TAPS_NO_STORE(1)
  TWO_TAPS_NO_STORE(2)
  TWO_TAPS_NO_STORE(3)
  TWO_TAPS_NO_STORE(4)
  TWO_TAPS_NO_STORE(5)
  TWO_TAPS_NO_STORE(6)
  TWO_TAPS_NO_STORE(7)
  TWO_TAPS_NO_STORE(8)
  TWO_TAPS_NO_STORE(9)
  TWO_TAPS_NO_STORE(10)
  TWO_TAPS_NO_STORE(11)

  ldd r4, r5, sp[0]
  ldd r6, r7, sp[1]
  retsp STACKWORDS
.conv_s32_24t_cpu_tmp:
  .size conv_s32_24t_cpu, .conv_s32_24t_cpu_tmp-conv_s32_24t_cpu
  .align  4
  .cc_bottom conv_s32_24t_cpu.function

  .set  conv_s32_24t_cpu.nstackwords, STACKWORDS
  .globl  conv_s32_24t_cpu.nstackwords
  .set  conv_s32_24t_cpu.maxcores,1
  .globl  conv_s32_24t_cpu.maxcores
  .set  conv_s32_24t_cpu.maxtimers,0
  .globl  conv_s32_24t_cpu.maxtimers
  .set  conv_s32_24t_cpu.maxchanends,0
  .globl  conv_s32_24t_cpu.maxchanends

#endif // defined(__XS2A__) || defined(__XS3A__)
