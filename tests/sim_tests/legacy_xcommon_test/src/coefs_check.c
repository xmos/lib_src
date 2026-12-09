// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#include <stddef.h>
#include "src_ff3_fir_coefs.h"
#include "src_rat_fir_coefs.h"

// Links only if lib_src defines the tables of the set that application code selects
int coefs_check(void)
{
    const void * volatile tables[] = {SRC_FF3_FIR_COEFS, SRC_RAT_FIR_DS_COEFS, SRC_RAT_FIR_US_COEFS};

    for (unsigned i = 0; i < sizeof(tables) / sizeof(tables[0]); ++i) {
        if (tables[i] == NULL)
            return 1;
    }
    return 0;
}
