// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.
#ifndef _SRC_COEFS_LEVEL_H_
#define _SRC_COEFS_LEVEL_H_

/**
 * Coefficient set selection, set by the CMake variable LIB_SRC_COEFS.
 *
 * 0 (LIB_SRC_COEFS=HEADROOM, default): Set H. Each converting path attenuates by
 *   at least 1/(sqrt(2) * peak passband gain), so a full-scale fs/4 sine (peak +3 dB)
 *   does not saturate.
 * 1 (LIB_SRC_COEFS=ABSOLUTE): Set A. Passband gain is 0 dB; signals with
 *   intersample peaks above full scale saturate.
 */
#ifndef SRC_COEFS_ABSOLUTE_LEVEL
#define SRC_COEFS_ABSOLUTE_LEVEL    0
#endif

#if (SRC_COEFS_ABSOLUTE_LEVEL != 0) && (SRC_COEFS_ABSOLUTE_LEVEL != 1)
#error "SRC_COEFS_ABSOLUTE_LEVEL must be 0 (HEADROOM) or 1 (ABSOLUTE); set it with the CMake variable LIB_SRC_COEFS"
#endif

#endif // _SRC_COEFS_LEVEL_H_
