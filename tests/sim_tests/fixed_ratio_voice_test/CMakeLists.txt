cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)

# One config per filter and target, see src/fileio_app.c
set(CONFIGS 3_72t_scalar_xs2 3_72t_scalar_xs3 3_72t 3_96t 3_2_96t 3_2_48t)

set(target_3_72t_scalar_xs2 XCORE-200-EXPLORER)
set(target_3_72t_scalar_xs3 XK-EVK-XU316)
set(target_3_72t            XK-EVK-XU316)
set(target_3_96t            XK-EVK-XU316)
set(target_3_2_96t          XK-EVK-XU316)
set(target_3_2_48t          XK-EVK-XU316)

# The scalar tests check the output bit-exactly
set(flags_3_72t_scalar_xs2  -DTEST_3_72T -DSRC_USE_VPU=0)
set(flags_3_72t_scalar_xs3  -DTEST_3_72T -DSRC_USE_VPU=0)
set(flags_3_72t             -DTEST_3_72T)
set(flags_3_96t             -DTEST_3_96T)
set(flags_3_2_96t           -DTEST_3_2_96T)
set(flags_3_2_48t           -DTEST_3_2_48T)

include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)

foreach(config ${CONFIGS})
    project(fixed_ratio_voice_test)
    set(APP_HW_TARGET ${target_${config}})
    set(APP_XC_SRCS "")
    set(APP_C_SRCS src/fileio_app.c)
    set(APP_INCLUDES src)
    set(APP_COMPILER_FLAGS_${config} -O3 -g -report -mno-dual-issue ${flags_${config}})
    XMOS_REGISTER_APP()
    unset(APP_COMPILER_FLAGS_${config})
endforeach()
endif()
