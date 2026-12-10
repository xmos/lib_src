// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#if defined(__XS3A__)

// Constant vectors used by the conv_ and fir_ VPU kernels:
//   [0  -  7] zeros, used as the vlsat shift vector (saturate only, no shift)
//   [8  - 15] q30 ones, used with vlmaccr to sum the 8 saturated lanes exactly

.section .cp.rodata, "ac", @progbits
.align 8
.globl src_vpu_sat_sum_consts
.type src_vpu_sat_sum_consts, @object
src_vpu_sat_sum_consts:
.word 0, 0, 0, 0, 0, 0, 0, 0
.word 0x40000000, 0x40000000, 0x40000000, 0x40000000
.word 0x40000000, 0x40000000, 0x40000000, 0x40000000
.size src_vpu_sat_sum_consts, 64

#endif
