cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)
project(test_memory_usage)

set(APP_HW_TARGET XK-EVK-XU316)
set(APP_C_SRCS src/memory_usage.c)
set(APP_XC_SRCS "")
set(APP_INCLUDES src)

include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)

set(MEMORY_USAGE_COMMON_FLAGS
    -Os
    -g
    -Wall
    -Wno-missing-braces
    -Wno-xcore-fptrgroup
    -report
)

macro(memory_profile name api vpu)
    set(APP_COMPILER_FLAGS_${name}
        ${MEMORY_USAGE_COMMON_FLAGS} -DSRC_USE_VPU=${vpu}
        -DMEMORY_USAGE_API=${api} -DMEMORY_USAGE_ENABLED=1)
    set(APP_COMPILER_FLAGS_baseline_${name}
        ${MEMORY_USAGE_COMMON_FLAGS} -DSRC_USE_VPU=${vpu}
        -DMEMORY_USAGE_API=${api} -DMEMORY_USAGE_ENABLED=0)
endmacro()

# These numbers select the corresponding MEMORY_USAGE_API branches in memory_usage.c.
memory_profile(asrc_scalar 1 0)
memory_profile(asrc_vpu 1 1)
memory_profile(ssrc_scalar 2 0)
memory_profile(ssrc_vpu 2 1)
memory_profile(fixed_ds3 3 0)
memory_profile(fixed_os3 4 0)
memory_profile(fixed_3_72t_scalar 5 0)
memory_profile(fixed_3_72t_vpu 5 1)
memory_profile(fixed_3_96t 6 1)
memory_profile(fixed_3_2_96t 8 1)
memory_profile(fixed_3_2_48t 10 1)
memory_profile(async_fifo 7 0)
memory_profile(asrc_task 9 1)

XMOS_REGISTER_APP()
