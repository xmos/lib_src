cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)

# One config per filter and target, see src/fileio_app.c
set(CONFIGS ff3v_xs2 ff3v_xs3 ff3_72t ff3_96t rat)

set(target_ff3v_xs2 XCORE-200-EXPLORER)
set(target_ff3v_xs3 XK-EVK-XU316)
set(target_ff3_72t  XK-EVK-XU316)
set(target_ff3_96t  XK-EVK-XU316)
set(target_rat      XK-EVK-XU316)

# The ff3v tests check the scalar output bit-exactly
set(flags_ff3v_xs2  -DTEST_FF3V -DSRC_USE_VPU=0)
set(flags_ff3v_xs3  -DTEST_FF3V -DSRC_USE_VPU=0)
set(flags_ff3_72t   -DTEST_FF3_72T)
set(flags_ff3_96t   -DTEST_FF3_96T)
set(flags_rat       -DTEST_RAT)

# Generate the 72 and 96 tap test coefficients with python at build time
set(AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR}/src/src.autogen)
file(RELATIVE_PATH REL_AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR} ${AUTOGEN_DIR})
set(COEF_FILE_GEN_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../python/lib_src/voice)
foreach(taps 72 96)
    math(EXPR taps_per_phase "${taps} / 3" OUTPUT_FORMAT DECIMAL)
    add_custom_command(
        OUTPUT ${AUTOGEN_DIR}/test_src_${taps}t_coefs.c
        COMMAND python -m lib_src.voice.generate ff3 --output_dir ${AUTOGEN_DIR}
                --num_taps_per_phase ${taps_per_phase} --num_phases 3 --name test_src_${taps}t
        DEPENDS ${COEF_FILE_GEN_DIR}/generate.py ${COEF_FILE_GEN_DIR}/design.py ${COEF_FILE_GEN_DIR}/codegen.py
                ${COEF_FILE_GEN_DIR}/../headroom.py
        COMMENT "Generate ${taps} tap ff3 filter coefficients file"
        VERBATIM
    )
    add_custom_target(filter_coef_generation_${taps}t
                      DEPENDS ${AUTOGEN_DIR}/test_src_${taps}t_coefs.c)
endforeach()
set(srcs_ff3_72t ${REL_AUTOGEN_DIR}/test_src_72t_coefs.c)
set(srcs_ff3_96t ${REL_AUTOGEN_DIR}/test_src_96t_coefs.c)

include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)

foreach(config ${CONFIGS})
    project(fixed_ratio_voice_test)
    set(APP_HW_TARGET ${target_${config}})
    set(APP_XC_SRCS "")
    set(APP_C_SRCS src/fileio_app.c ${srcs_${config}})
    set(APP_INCLUDES src ${REL_AUTOGEN_DIR})
    set(APP_COMPILER_FLAGS_${config} -O3 -g -report -mno-dual-issue ${flags_${config}})
    XMOS_REGISTER_APP()
    unset(APP_COMPILER_FLAGS_${config})
endforeach()

add_dependencies(fixed_ratio_voice_test_ff3_72t filter_coef_generation_72t)
add_dependencies(fixed_ratio_voice_test_ff3_96t filter_coef_generation_96t)
endif()
