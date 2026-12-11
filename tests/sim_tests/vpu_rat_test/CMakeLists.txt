cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
project(vpu_rat_test)

set(APP_HW_TARGET XK-EVK-XU316)

set(APP_PCA_ENABLE ON)

include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)

set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)

# hr builds use the headroom coefficients, abs the absolute-level ones
foreach(config hr abs)
    if(config STREQUAL "abs")
        set(LIB_SRC_COEFS ABSOLUTE)
    else()
        set(LIB_SRC_COEFS HEADROOM)
    endif()
    set(APP_COMPILER_FLAGS_${config} "-g" "-O3" "-mno-dual-issue")
    XMOS_REGISTER_APP()
    unset(APP_COMPILER_FLAGS_${config})
endforeach()
endif()
