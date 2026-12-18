# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Python models, filter design and code generation for lib_src.

Modules:
    design   -- filter design, polyphase decomposition and quantisation
    codegen  -- writers for the generated C coefficient files
    generate -- generates the coefficient files of one filter (python -m lib_src.generate)
    coefs    -- generates and checks every coefficient file (python -m lib_src.coefs)
    headroom -- fixed-point rules of the coefficient tables
"""
