|newpage|

.. _asrc_task_header:

*********
ASRC Task
*********

The ASRC library provides a function call that operates on blocks of samples whereas typical `XMOS`
audio IO libraries provide streaming audio one sample at a time. The ASRC task wraps up the core ASRC function with all of the other lower level APIs (eg. FIFO) and required sample change and initialisation logic. It provides a simple-to-use and generic ASRC conversion block suitable for integration into practical designs. It is fully re-entrant permitting multiple instances within a project supporting multiple (or bi-directional) sample rates and audio clock domain bridges.

.. figure:: images/asrc_task_layers.drawio.png
   :scale: 50 %
   :alt: ASRC Thread Usage

   ASRC task layer diagram.

Operation
=========

The ASRC task handles bridging between two asynchronous audio sources. It has an input side and output side. The input samples are provided over a channel allowing the source to be placed on a different `xcore` tile if needed. The output side sample interface is via an asynchronous FIFO meaning the consumer must reside on the same `xcore` tile as the ASRC. The ASRC task uses a minimum of one thread but may be configured to use many depending on processing requirements.

.. figure:: images/ASRC_block_threads.png
   :scale: 80 %
   :alt: ASRC Thread Usage

   ASRC task threads and producer and consumer interfaces.


Both input and output interfaces must specify the nominal sample rate required and additionally the input must specify a channel count. The output channel count will be set to the same as the input channel count automatically once the ASRC has automatically configured itself. A timestamp indicating the time of the production of the last input sample and the consumption of the first output sample must also be supplied which allows the ASRC FIFO to calculate the rate and phase difference. Each time either the input or output nominal sample rate or the channel count changes the ASRC subsystem automatically re-configures itself and restarts with the new settings.

The ASRC Task supports the following nominal sample rates for input and output:

    - 44.1 kHz
    - 48 kHz
    - 88.2 kHz
    - 96 kHz
    - 176.4 kHz
    - 192 kHz

Because the required compute for multi-channel systems may exceed the performance limit of a single thread, the ASRC subsystem is able to make use of multiple threads in parallel to achieve the required conversion within the sample time period. It uses a dynamic fork and join architecture to share the ASRC workload across multiple threads each time a batch of samples is processed. The threads must all reside on the same tile as the ASRC task due to them sharing input and output buffers. The workload and buffer partitioning is dynamically computed by the ASRC task at stream startup and is constrained by the user at compile time to set maximum limits of both channel count and worker threads.

The number of threads that are required depends on the required channel count and sample rates required. Higher sample rates require more MIPS. The amount of thread MHz (and consequently how many threads) required can be *roughly* calculated using the following formulae:

    - Total thread MHz required for VPU-equipped xcore devices = 0.15 * Max channel count * (Max SR input kHz + Max SR output kHz)
    - Total thread MHz required for xcore-200 = 0.3 * Max channel count * (Max SR input kHz + Max SR output kHz)

The difference between these estimates is due to the Vector Processing Unit (VPU), which accelerates the internal filters used by the ASRC. For example:

    - A two channel system supporting up to 192kHz input and output will require about (0.15 * (192 + 192) * 2) ~= 115 thread MHz. On a 600MHz xcore device, a single thread will likely be capable of handling this stream if no more than five threads are active.

    - An eight channel system consisting of either 44.1kHz or 48kHz input with maximum output rate of 192kHz will require about (0.15 * (48 + 192) * 8) ~= 288 thread MHz. On a 600MHz xcore device, this can be adequately provided by four threads, assuming the device supports up to eight active threads.

In reality the amount of thread MHz needed will be lower than the above formulae suggest since subsequent ASRC channels after the first can share some of the calculations. This results in about at 10% performance requirement reduction per additional channel per worker thread. Increasing the input frame size in the ASRC task may also reduce the MHz requirement a few % at the cost of larger buffers and a slight latency increase.

.. warning::
    Exceeding the processing time available by specifying a channel count, input/output rates, number of worker threads or device clock speed may result in at best choppy audio or a blocked ASRC task if the overrun is persistent.

It is strongly recommended that the system is tested for the desired channel count and input and output sample rates. An optional timing calculation and check is provided in the ASRC to allow characterisation at run-time which can be found in the `asrc_task.c` source code.

The low level ASRC processing function call API accepts a minimum input frame size of four whereas most XMOS audio interfaces provide a single sample period frame. The ASRC subsystem integrates a serial to block back to serial conversion to support this. The input side works by stealing cycles from the ASRC using an interrupt and notifies the main ASRC loop using a single channel end when a complete frame of double buffered is available to process. The ASRC output side is handled by the asynchronous FIFO which supports a block `put` with single sample `get` and thus provides de-serialisation intrinsically.


Memory utilisation
==================

The ASRC task profile includes the ASRC and FIFO. For the XS3 measurement
method, see :ref:`xs3_memory_measurement`.

.. BEGIN GENERATED MEMORY ASRC TASK

.. list-table:: Incremental XS3 memory usage by API profile (bytes)
   :header-rows: 1
   :width: 100%
   :widths: 40 15 15 15 15

   * - API profile
     - Code
     - Stack
     - Library data
     - Total
   * - ASRC task API (includes ASRC)
     - 7936
     - 4928
     - 22744
     - 35608

.. END GENERATED MEMORY ASRC TASK

Latency characterisation
========================

The latency shown by ASRC Task depends on many factors:

    - Input sample rate (dynamically variable)
    - Output sample rate (dynamically variable)
    - ASRC filter stages latency (fixed based on input and output sample rates)
    - FIFO sizing (statically or dynamically variable by user)
    - ASRC sample processing block size (default of 4 which is the minimum for the ASRC and recommended for most applications)

The input and output sample rate are defined by the application and are not negotiable. The ASRC filters have fixed group delay according to the input and output rates. The underlying filter delay can be found in :ref:`ASRC latency characterisation section <asrc_latency_header>` and typically dominates the total delay.

The ASRC sample block processing size is nominally 4 but can be increased to 8, 16 or 32 to slightly reduce the MIPS required to run the processing but will incur extra delay. The case for the block size of 4 is already accounted for in the ASRC filter stage figures.

FIFO sizing is the major variable which the user has control over. The FIFO size is configurable and is a trade-off between PPM lock range required, output sample rate and desired latency. It is also partly governed by the maximum upsample ratio since, when upsampling, multiple samples are produced for a single input sample and hence the FIFO needs to be larger to accommodate a whole block.

See the :ref:`Practical FIFO sizing <asynchronous_FIFO_practical_sizing>` section for more details.

The total delay can be calculated as follows::

    GROUP_DELAY = ((INPUT_BLOCK_SIZE - 4) / INPUT_SAMPLE_RATE) + ASRC_FILTER_DELAY + (OUTPUT_FIFO_LENGTH / OUTPUT_SAMPLE_RATE / 2)


API & usage
===========

The ASRC Task consists of a task to which various data structures must be declared and passed:

    - A pointer to instance of the `asrc_in_out_t` structure which contains buffers, stream information and ASRC task state.
    - A pointer to the FIFO used at the output side of the ASRC task.
    - The length of the FIFO passed in above.

In addition the following two functions may be declared in a user `C` file (note that `XC` does not handle function pointers):

    - The callback function from ASRC task which receives samples over a channel from the producer.
    - A callback initialisation function which registers the callback function into the `asrc_in_out_t` struct

If these are not defined, then a default receive implementation will be used which is matched with the
``send_asrc_input_samples_default()`` function on the user's producer side. This should be sufficient for typical usage.

.. note:: ``ASRC task`` must have ``asrc_task_config.h`` defined in the user application which sets various static settings for the ASRC. See :ref:`ASRC task API <asrc_task_api>` for details or reference `AN02003: SPDIF/ADAT/I2S Receive to I2S Slave Bridge with ASRC <https://www.xmos.com/file/an02003>`_ as an example.

The example application launches the producer, ASRC task, and consumer from C. C applications can share the ASRC and FIFO structures between jobs without XC's ``unsafe`` qualifier.

The required FIFO length depends on the sample rates and PPM lock range; see :ref:`Practical FIFO sizing <asynchronous_FIFO_practical_sizing>`.

.. literalinclude:: ../../../examples/app_asrc_task/src/asrc_task_test.c
   :language: c
   :start-at: #define FIFO_LENGTH
   :end-at: #define FIFO_LENGTH

The example declares the producer and consumer jobs; the library declares the ASRC task:

.. literalinclude:: ../../../examples/app_asrc_task/src/asrc_task_test.c
   :language: c
   :start-at: DECLARE_JOB(producer,
   :end-at: DECLARE_JOB(consumer,

The main function allocates the channel, registers the optional custom receive callback, and launches the jobs:

.. literalinclude:: ../../../examples/app_asrc_task/src/asrc_task_test.c
   :language: c
   :start-at: int main(void)


An example of the user-defined `C` function for receiving the input samples is shown below along with the user callback registration function. The `receive_asrc_input_samples()` function must be as short as possible because it steals cycles from the ASRC task operation. Because this function is not called until the first channel word is received from the producer, the `chanend_in_word()` operations will happen straight away and not block as long as the producer immediately produces all required samples.

.. literalinclude:: ../../../lib_src/src/asrc_task/asrc_task.c
   :start-at: Default implementation of receive
   :end-at: END ASRC_TASK_ISR_CALLBACK_ATTR

Note that the producing side of the above transaction must match the channel protocol. For this example, the producer must send the following items across the channel in order:

    - The nominal input sample rate.
    - The input time stamp of the last sample received.
    - The input channel count of the current frame.
    - The samples from 0..n.

Because a `streaming` channel is used the back-pressure on the producer side will be very low because the channel outputs will be buffered and the receive callback will always respond to the received words.

This callback function helps bridge between `sample based` systems and the block-based nature of the underlying ASRC functions without consuming an extra thread.

.. _asrc_task_example:

Running the example
===================

The example application is in ``examples/app_asrc_task``. With the XMOS XTC tools installed, build and run it from the repository root::

    cd examples/app_asrc_task
    cmake -B build -G "Unix Makefiles"
    xmake -C build
    xrun --xscope-file xscope bin/app_asrc_task.xe

The application runs continuously and generates a 1 kHz sine wave on 8 channels which is upsampled from 44.1 kHz to 96 kHz.
The example's producer and consumer run alongside the ASRC task. The ASRC
task forks additional workers as needed; the FIFO is shared memory, not a
separate thread.

.. uml::
   :caption: ASRC task example threads and data flow
   :alt: A producer sends eight-channel audio to the ASRC task over a channel. ASRC workers process the audio, which passes through a shared FIFO to a consumer. The producer and consumer also send probes to xscope.
   :width: 100%

   @startuml
   left to right direction
   hide stereotype

   !include ../thread_diagram_style.puml

   rectangle "Producer thread" <<thread>> {
     rectangle "Sine generator\n8 channels, 44.1 kHz" as producer
     rectangle "xscope input\n2 channels" as input_probe
   }
   rectangle "ASRC task thread" <<thread>> {
     rectangle "Receive samples\nand process ASRC" as asrc
   }
   rectangle "Additional ASRC\nworker threads" <<thread>> {
     rectangle "ASRC workers\nup to 3" as workers
   }
   rectangle "Asynchronous FIFO\n(shared memory)" as fifo
   rectangle "Consumer thread" <<thread>> {
     rectangle "Pull samples\n8 channels, 96 kHz" as consumer
     rectangle "xscope output\n2 channels" as output_probe
   }

   producer --> asrc : channel
   ' PlantUML rotates directional links in a left-to-right diagram.
   asrc ..left.> workers : fork / join
   asrc --> fifo : put
   fifo --> consumer : get
   producer -[norank]-> input_probe
   consumer -[norank]-> output_probe
   @enduml

Stop the run with Ctrl-C after about one second to keep the xscope capture short.
The command writes ``xscope.vcd`` in the application directory.
Open it with a VCD viewer such as GTKWave, select the input and output probes, and set their display format to signed decimal and analog.
Note that only two input and output channels are shown in the xscope capture to avoid breaking timing.

.. figure:: images/asrc_task_scope.png
   :width: 100%
   :alt: ASRC task input and output signals in GTKWave

   Example xscope capture of the ASRC task input and output signals.

The console prints the configuration of the producer, including the input sample rate and the number of channels,
as well as the maximum timescale of the ASRC task operation versus the limit. You can see that, in this case,
the ASRC task operates well within the specified time limit, indicating that the processing load is manageable for the given configuration.

.. code-block:: console

    Config producer 44100 8
    Input fs: 44100 Output fs: 96000
    FIFO init channels: 8 length: 60
    num_jobs: 4, MAX_ASRC_THREADS: 4, asrc_channel_count: 8
    schedule: 0, num_channels: 2, channel_start_idx: 0
    schedule: 1, num_channels: 2, channel_start_idx: 2
    schedule: 2, num_channels: 2, channel_start_idx: 4
    schedule: 3, num_channels: 2, channel_start_idx: 6
    max_channels_per_instance: 2
    ASRC process_time_limit: 9068
    3418
    3422
    3424
    3427
    3434
    3439
    3442
    3443
    3444




.. _asrc_task_api:

The API for ASRC task is shown below:

.. doxygengroup:: src_asrc_task
   :content-only:

