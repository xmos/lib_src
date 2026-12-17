cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)

# One config per filter and target, see src/fileio_app.c
set(CONFIGS 3_72t_remez_xs2 3_72t_remez_xs3 3_72t_remez_vpu 3_72t_kaiser 3_96t_kaiser 3_2_96t_kaiser)

set(target_3_72t_remez_xs2 XCORE-200-EXPLORER)
set(target_3_72t_remez_xs3 XK-EVK-XU316)
set(target_3_72t_remez_vpu XK-EVK-XU316)
set(target_3_72t_kaiser    XK-EVK-XU316)
set(target_3_96t_kaiser    XK-EVK-XU316)
set(target_3_2_96t_kaiser  XK-EVK-XU316)

# 3_72t_remez_xs2 and _xs3 check the scalar output bit-exactly, 3_72t_remez_vpu the XS3 default
set(flags_3_72t_remez_xs2  -DTEST_3_72T_REMEZ -DSRC_USE_VPU=0)
set(flags_3_72t_remez_xs3  -DTEST_3_72T_REMEZ -DSRC_USE_VPU=0)
set(flags_3_72t_remez_vpu  -DTEST_3_72T_REMEZ)
set(flags_3_72t_kaiser     -DTEST_3_72T_KAISER)
set(flags_3_96t_kaiser     -DTEST_3_96T_KAISER)
set(flags_3_2_96t_kaiser   -DTEST_3_2_96T_KAISER)

# Generate the 72 tap Kaiser coefficients, which lib_src does not hold, with python at build time
set(AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR}/src/src.autogen)
file(RELATIVE_PATH REL_AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR} ${AUTOGEN_DIR})
set(COEF_FILE_GEN_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../python/lib_src/voice)
add_custom_command(
    OUTPUT ${AUTOGEN_DIR}/coeffs_src_3_72t_kaiser.c
    COMMAND python -m lib_src.voice.generate 3_72t_kaiser --output_dir ${AUTOGEN_DIR}
    DEPENDS ${COEF_FILE_GEN_DIR}/generate.py ${COEF_FILE_GEN_DIR}/design.py ${COEF_FILE_GEN_DIR}/codegen.py
            ${COEF_FILE_GEN_DIR}/../headroom.py
    COMMENT "Generate the 3_72t_kaiser filter coefficients file"
    VERBATIM
)
add_custom_target(filter_coef_generation DEPENDS ${AUTOGEN_DIR}/coeffs_src_3_72t_kaiser.c)
set(srcs_3_72t_kaiser ${REL_AUTOGEN_DIR}/coeffs_src_3_72t_kaiser.c)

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

add_dependencies(fixed_ratio_voice_test_3_72t_kaiser filter_coef_generation)
endif()
