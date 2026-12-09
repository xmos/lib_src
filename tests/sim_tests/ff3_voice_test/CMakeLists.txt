cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
set(APP_PCA_ENABLE ON)
set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)
include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)
set(APP_INCLUDES src)

# The _abs builds use the absolute-level coefficients
set(ARCH xs2 xs2_abs xs3 xs3_abs)

foreach(arch ${ARCH})
    if(arch MATCHES "^xs3")
        set(target "XK-EVK-XU316")
    else()
        set(target "XCORE-200-EXPLORER")
    endif()
    if(arch MATCHES "_abs$")
        set(LIB_SRC_COEFS ABSOLUTE)
    else()
        set(LIB_SRC_COEFS HEADROOM)
    endif()
    project(ff3_voice_test)
    set(APP_HW_TARGET ${target})
    set(APP_COMPILER_FLAGS_${arch}  -O3
                                    -g
                                    -report
                                    -mno-dual-issue
    )
    XMOS_REGISTER_APP()
    unset(APP_COMPILER_FLAGS_${arch})
endforeach()
endif()
