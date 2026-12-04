cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
set(APP_PCA_ENABLE ON)
set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)
include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)
set(APP_INCLUDES src)

# xs2_abs builds with the absolute-level coefficients
set(ARCH xs2 xs2_abs xs3)

foreach(arch ${ARCH})
    if(arch STREQUAL "xs3")
        set(target "XK-EVK-XU316")
    else()
        set(target "XCORE-200-EXPLORER")
    endif()
    if(arch STREQUAL "xs2_abs")
        set(coefs_flag -DSRC_COEFS_ABSOLUTE_LEVEL=1)
    else()
        set(coefs_flag "")
    endif()
    project(ff3_voice_test)
    set(APP_HW_TARGET ${target})
    set(APP_COMPILER_FLAGS_${arch}  -O3
                                    -g
                                    -report
                                    -mno-dual-issue
                                    ${coefs_flag}
    )
    XMOS_REGISTER_APP()
    unset(APP_COMPILER_FLAGS_${arch})
endforeach()
endif()
