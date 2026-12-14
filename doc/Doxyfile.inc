# This file provides overrides to the Doxyfile configuration

PROJECT_NAME           = lib_src
PROJECT_BRIEF          = "Sample rate conversion"

INPUT                  = ../lib_src/api ../lib_src/src ../lib_src/src/fixed_factor_of_3_voice ../lib_src/src/fixed_factor_vpu_voice ../lib_src/src/asrc_task

PREDEFINED             = C_API= EXTERN_C= UNSAFE= __DOXYGEN__=1

EXTRACT_ALL            = YES

