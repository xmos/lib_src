cmake_minimum_required(VERSION 3.21)
include($ENV{XMOS_CMAKE_PATH}/xcommon.cmake)

if(NOT BUILD_NATIVE)
project(vpu_ff3_test)

set(APP_HW_TARGET XK-EVK-XU316)

set(APP_PCA_ENABLE ON)

set(XMOS_SANDBOX_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../../)

# <taps>t builds use the headroom coefficients, <taps>t_abs the absolute-level ones
set(CONFIGS 72t 72t_abs 96t 96t_abs)
set(NUM_PHASES 3)

foreach(config ${CONFIGS})
    string(REGEX MATCH "^[0-9]+" taps ${config})
    if(config MATCHES "_abs$")
        set(LIB_SRC_COEFS ABSOLUTE)
    else()
        set(LIB_SRC_COEFS HEADROOM)
    endif()
    math(EXPR taps_per_phase "${taps} / ${NUM_PHASES}" OUTPUT_FORMAT DECIMAL)
    set( AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR}/src/src.autogen )
    file(RELATIVE_PATH REL_AUTOGEN_DIR ${CMAKE_CURRENT_LIST_DIR} ${AUTOGEN_DIR})

    set(AUTOGEN_C_FILE  ${AUTOGEN_DIR}/test_src_${taps}t_coefs.c)
    set(REL_AUTOGEN_C_FILE  ${REL_AUTOGEN_DIR}/test_src_${taps}t_coefs.c)

    set(AUTOGEN_H_FILE  ${AUTOGEN_DIR}/test_src_${taps}t_coefs.h)

    set(COEF_FILE_GEN_DIR ${CMAKE_CURRENT_LIST_DIR}/../../../python/lib_src/voice)
    set(COEF_FILE_GEN_ARGS ff3 --output_dir ${AUTOGEN_DIR} --num_taps_per_phase ${taps_per_phase} --num_phases ${NUM_PHASES} --name test_src_${taps}t)

    message(STATUS "args = ${COEF_FILE_GEN_ARGS}")

    if(NOT TARGET filter_coef_generation_${taps}t)
        add_custom_command(
            OUTPUT ${AUTOGEN_C_FILE}
            COMMAND python -m lib_src.voice.generate ${COEF_FILE_GEN_ARGS}
            DEPENDS ${COEF_FILE_GEN_DIR}/generate.py ${COEF_FILE_GEN_DIR}/design.py ${COEF_FILE_GEN_DIR}/codegen.py
                    ${COEF_FILE_GEN_DIR}/../headroom.py
            COMMENT "Generate ff3 filter coefficients file"
            VERBATIM
        )

        add_custom_target(filter_coef_generation_${taps}t
                        DEPENDS ${AUTOGEN_C_FILE})
    endif()

    set(APP_COMPILER_FLAGS_${config}    "-g"
                                        "-O3"
                                        "-mno-dual-issue"
                                        "-DNUM_TAPS=${taps}"
    )

    include(${CMAKE_CURRENT_LIST_DIR}/../../../examples/deps.cmake)

    set(APP_XC_SRCS "")
    set(APP_C_SRCS      src/fileio_app.c ${REL_AUTOGEN_C_FILE})
    set(APP_INCLUDES    ${REL_AUTOGEN_DIR})

    XMOS_REGISTER_APP()

    unset(APP_COMPILER_FLAGS_${config})

    foreach(target ${APP_BUILD_TARGETS})
        add_dependencies(${target} filter_coef_generation_${taps}t)
    endforeach()

endforeach()
endif()

