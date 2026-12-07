// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#ifndef _SRC_COEFS_LEVEL_H_
#define _SRC_COEFS_LEVEL_H_

#if defined(__src_conf_h_exists__) && __src_conf_h_exists__
#include "src_conf.h"
#endif

/**
 * Coefficient set selection.
 *
 * 0 (default): headroom coefficients. Converting paths attenuate by 3.1 dB
 *   (further by the peak passband gain where it exceeds 0 dB) so that full-scale
 *   signals with intersample peaks (e.g. a full-scale fs/4 sine) do not saturate or overflow.
 * 1: absolute-level coefficients. Output level equals input level, but signals
 *   with intersample peaks above full scale saturate (or wrap in the VPU voice
 *   converters).
 *
 * Set with -DSRC_COEFS_ABSOLUTE_LEVEL=1 or in src_conf.h.
 */
#ifndef SRC_COEFS_ABSOLUTE_LEVEL
#define SRC_COEFS_ABSOLUTE_LEVEL    0
#endif

#endif // _SRC_COEFS_LEVEL_H_
