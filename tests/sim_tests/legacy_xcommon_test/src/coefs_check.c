// Copyright 2026 XMOS LIMITED.
// This Software is subject to the terms of the XMOS Public Licence: Version 1.

#include <stddef.h>
#include "src_ff3_fir_coefs.h"
#include "src_rat_fir_coefs.h"

// Links only if lib_src defines the tables of the set that application code selects
int coefs_check(void)
{
    const void * volatile tables[] = {src_ff3_fir_coefs, src_rat_fir_ds_coefs, src_rat_fir_us_coefs};

    for (unsigned i = 0; i < sizeof(tables) / sizeof(tables[0]); ++i) {
        if (tables[i] == NULL)
            return 1;
    }
    return 0;
}
