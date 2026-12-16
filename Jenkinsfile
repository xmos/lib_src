// This file relates to internal XMOS infrastructure and should be ignored by external users

@Library('xmos_jenkins_shared_library@v0.56.0') _

getApproval()

def withResetXTAG(String target, Closure body) {
    // Clear stale acquisition state left by a failed run before resetting.
    sh 'rm -f ~/.xtag/acquired'
    sh "xtagctl reset_all ${target}"
    withXTAG([target], body)
}

pipeline {
  agent none
    options {
        buildDiscarder(xmosDiscardBuildSettings(onlyArtifacts = false))
        skipDefaultCheckout()
        timestamps()
    }
    parameters {
        string(
            name: 'TOOLS_VERSION_XS',
            defaultValue: '15.3.1',
            description: 'The xcore.ai (XS) XTC tools version'
        )
        string(
            name: 'TOOLS_VERSION_VX',
            defaultValue: 'bob@develop',
            description: 'The XCORE-400 (VX) tools version (bob)'
        )
        string(
            name: 'TOOLS_VERSION_VX_XCC',
            defaultValue: 'slipgate@master:145',
            description: 'The XCORE-400 (VX) XTC tools version (slipgate)'
        )
        string(
            name: 'XMOSDOC_VERSION',
            defaultValue: 'v8.1.2',
            description: 'The xmosdoc version'
        )
        string(
            name: 'INFR_APPS_VERSION',
            defaultValue: 'v3.6.0',
            description: 'The infr_apps version'
        )
    }
    stages {
        stage('Setup') {
            agent {
                label 'linux'
            }
            steps {
                script {
                    def (server, user, repo) = extractFromScmUrl()
                    env.REPO_NAME = repo
                }
            }
        }

        stage ('Build and test') {
            parallel {
                stage('Build, SNR plots and docs') {
                    stages {
                        stage('Build and checks') {
                            agent {
                                label 'x86_64 && linux'
                            }
                            stages {
                                stage('Build examples') {
                                    steps {
                                        println "Stage running on ${env.NODE_NAME}"
                                        dir(REPO_NAME) {
                                            checkoutScmShallow()
                                            dir("examples") {
                                                withTools(params.TOOLS_VERSION_XS) {
                                                    xcoreBuild()
                                                }
                                            }
                                        } // dir("${REPO_NAME}")
                                    } // steps
                                }  // stage('Build examples')

                                stage('Library checks') {
                                    steps {
                                        warnError("Repo checks failed"){
                                            runRepoChecks("${WORKSPACE}/${REPO_NAME}")
                                        }
                                    }
                                }

                                stage("Archive sandbox") {
                                    steps {
                                        archiveSandbox(REPO_NAME)
                                    }
                                }

                                stage('Legacy xcommon build') {
                                    steps {
                                        dir("${REPO_NAME}/tests/sim_tests/legacy_xcommon_test") {
                                            withTools(params.TOOLS_VERSION_XS) {
                                                sh 'xmake'
                                                // xsim returns the application's exit code, so a test failure fails this step.
                                                sh 'xsim bin/legacy_xcommon_test.xe'
                                            }
                                        }
                                    }
                                }
                            } // stages
                            post {
                                cleanup {
                                    xcoreCleanSandbox()
                                }
                            }
                        } // stage('Build and checks')

                        stage('SNR plots') {
                            agent {
                                label 'xcore.ai && uhubctl'
                            }
                            steps {
                                println "Stage running on ${env.NODE_NAME}"
                                dir(REPO_NAME) {
                                    checkoutScmShallow()
                                    withTools(params.TOOLS_VERSION_XS) {
                                        dir("tests"){
                                            createVenv(reqFile: "requirements.txt")
                                        }
                                        dir("tests/hw_tests/asrc_test_xscope_fileio") {
                                            xcoreBuild(archiveBins: false)
                                        }
                                        dir("doc/python") {
                                                withVenv('../../tests') {
                                                    withResetXTAG("XCORE-AI-EXPLORER") { xtagIds ->
                                                        sh "python -m doc_asrc.py --adapter-id " + xtagIds[0]
                                                        // The docs are built on a different node
                                                        stash name: 'doc_asrc_output', includes: '_build/**'
                                                    }
                                                } // withVenv
                                        } // dir("doc/python")
                                    } // withTools
                                } // dir(REPO_NAME)
                            } // steps
                            post {
                                cleanup {
                                    xcoreCleanSandbox()
                                }
                            } // post
                        }  // stage('SNR plots')

                        // Includes the characterisation plots from 'SNR plots'
                        stage('Build documentation') {
                            agent {
                                label 'documentation&&linux&&x86_64'
                            }
                            steps {
                                println "Stage running on ${env.NODE_NAME}"
                                dir(REPO_NAME) {
                                    checkoutScmShallow()

                                    dir("doc/python") {
                                        unstash 'doc_asrc_output'
                                    }
                                    warnError("Docs") {
                                        buildDocs()
                                    }
                                }
                            }
                            post {
                                cleanup {
                                    xcoreCleanSandbox()
                                }
                            } // post
                        } // stage('Build documentation')
                    } // stages
                } // stage('Build, SNR plots and docs')

                stage('Simulator tests') {
                    agent {
                        label 'x86_64 && linux'
                    }
                    steps {
                        println "Stage running on ${env.NODE_NAME}"
                        dir(REPO_NAME) {
                            checkoutScmShallow()
                        }
                        dir("${REPO_NAME}/tests") {
                            withTools(params.TOOLS_VERSION_XS) {
                                createVenv(reqFile: "requirements.txt")
                                withVenv {
                                    dir("model_tests") {
                                        sh "pytest -v -n auto --junitxml=pytest_result_model.xml" // Python models only, no xsim
                                    }
                                    dir("sim_tests") {
                                        sh "pytest -q ../test_usage_tables.py" // Committed resource usage tables match their JSON
                                        // The example tests run these binaries
                                        dir("../../examples") {
                                            xcoreBuild(archiveBins: false)
                                        }
                                        // Inside the venv: fixed_ratio_voice_test generates its coefficients with python at build time
                                        xcoreBuild(archiveBins: false)
                                        sh "pytest -n 1 -m prepare --junitxml=pytest_result_prepare.xml" // Host models and golden references
                                        sh "pytest -v -n auto --dist=worksteal -m main --junitxml=pytest_result_run.xml" // Run in parallel
                                        archiveArtifacts artifacts: "gprof_results*/*.png", allowEmptyArchive: true
                                        sh "pytest -q ../test_memory_usage.py"
                                    }
                                }
                            }
                        }
                    } // steps
                    post {
                        always {
                            junit "${REPO_NAME}/tests/model_tests/pytest_result_model.xml"
                            junit "${REPO_NAME}/tests/sim_tests/pytest_result_prepare.xml"
                            junit "${REPO_NAME}/tests/sim_tests/pytest_result_run.xml"
                            // Measured resource usage tables, to commit when a change is expected
                            archiveArtifacts artifacts: "${REPO_NAME}/tests/**/measured/**", allowEmptyArchive: true
                        }
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    }
                } // stage('Simulator tests')

                stage('Hardware tests') {
                    agent {
                        label 'xcore.ai && uhubctl'
                    }
                    steps {
                        println "Stage running on ${env.NODE_NAME}"
                        dir(REPO_NAME) {
                            checkoutScmShallow()
                            dir("tests") {
                                withTools(params.TOOLS_VERSION_XS) {
                                    createVenv(reqFile: "requirements.txt")
                                    dir("hw_tests") {
                                        xcoreBuild()
                                        withVenv {
                                            withResetXTAG("XCORE-AI-EXPLORER") { xtagIds ->
                                                sh "pytest -n1 --junitxml=pytest_hw.xml"
                                                sh "xrun --xscope --adapter-id ${xtagIds[0]} asynchronous_fifo_asrc_test/bin/asynchronous_fifo_asrc_test.xe"
                                            }
                                        } // withVenv
                                    } //  dir("hw_tests")
                                } // withTools
                            } // dir("tests")
                        } // dir (REPO_NAME)
                    } //steps
                    post {
                        always {
                            junit "${REPO_NAME}/tests/hw_tests/pytest_hw.xml"
                        }
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    } // post
                }  // stage('Hardware tests')

                stage('vx4 tests') {
                    agent {
                        label 'x86_64 && linux'
                    }
                    steps {
                        dir(REPO_NAME) {
                            checkoutScmShallow()
                        }
                        withTools(params.TOOLS_VERSION_VX) {
                            dir("${REPO_NAME}/tests/sim_tests/riscv32-xmos_test") {
                                xcoreBuild(archiveBins: false)
                                sh 'xsim bin/riscv32-xmos_test.xe'
                            }
                        }
                    }
                    post {
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    }
                } // stage('vx4 tests')

                stage('Slipgate tests') {
                    agent {
                        label 'x86_64 && linux'
                    }
                    stages {
                        stage('Build examples') {
                            steps {
                                dir(REPO_NAME) {
                                    checkoutScmShallow()
                                }
                                dir("${REPO_NAME}/examples") {
                                    withTools(params.TOOLS_VERSION_VX_XCC) {
                                        xcoreBuild(archiveBins: false, cmakeOpts: '-DAPP_HW_TARGET=XK-EVK-XU416')
                                    }
                                }
                            }
                        }

                        stage('Build and test MRHF and asynchronous FIFO') {
                            steps {
                                withTools(params.TOOLS_VERSION_VX_XCC) {
                                    dir("${REPO_NAME}/tests/sim_tests/asrc_vpu_test") {
                                        xcoreBuild(archiveBins: false, cmakeOpts: '-DAPP_HW_TARGET=XK-EVK-XU416')
                                    }
                                    dir("${REPO_NAME}/tests/sim_tests/asrc_test") {
                                        xcoreBuild(archiveBins: false, cmakeOpts: '-DAPP_HW_TARGET=XK-EVK-XU416')
                                    }
                                    dir("${REPO_NAME}/tests/sim_tests/ssrc_test") {
                                        xcoreBuild(archiveBins: false, cmakeOpts: '-DAPP_HW_TARGET=XK-EVK-XU416')
                                    }
                                    dir("${REPO_NAME}/tests") {
                                        createVenv(reqFile: "requirements.txt")
                                        withVenv {
                                            withEnv(["ASRC_TEST_PROFILE=vx4b", "SSRC_TEST_PROFILE=vx4b"]) {
                                                dir("sim_tests") {
                                                    sh "pytest -v test_mrhf.py::test_asrc_profile_selftest --junitxml=pytest_vx4_profile.xml"
                                                    sh "pytest -v test_asynchronous_fifo.py::test_asynchronous_fifo_output --junitxml=pytest_vx4_fifo.xml"
                                                    sh "pytest -v test_mrhf.py::test_prepare --junitxml=pytest_vx4_mrhf_prepare.xml"
                                                    // One session, so the measured MIPS tables include both converters
                                                    sh "pytest -v -n auto test_mrhf.py::test_asrc test_mrhf.py::test_ssrc --junitxml=pytest_vx4_mrhf.xml"
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    } // stages
                    post {
                        always {
                            junit testResults: "${REPO_NAME}/tests/sim_tests/pytest_vx4_profile.xml", allowEmptyResults: true
                            junit testResults: "${REPO_NAME}/tests/sim_tests/pytest_vx4_fifo.xml", allowEmptyResults: true
                            junit testResults: "${REPO_NAME}/tests/sim_tests/pytest_vx4_mrhf_prepare.xml", allowEmptyResults: true
                            junit testResults: "${REPO_NAME}/tests/sim_tests/pytest_vx4_mrhf.xml", allowEmptyResults: true
                            // Measured VX4 MIPS tables, to commit when a change is expected
                            archiveArtifacts artifacts: "${REPO_NAME}/tests/**/measured/**", allowEmptyArchive: true
                        }
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    }
                } // stage('Slipgate tests')
            } // parallel
        } // stage ('Build and test')

        stage('🚀 Release') {
            when {
                expression { triggerRelease.isReleasable() }
            }
            steps {
                triggerRelease()
            }
        }
    } // stages
} // pipeline
