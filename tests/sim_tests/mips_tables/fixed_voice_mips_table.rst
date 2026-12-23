.. _fig_fixed_voice_mhz:

.. list-table:: Voice SRC usage per channel
   :header-rows: 1
   :width: 100%
   :widths: 26 10 10 22 16 16

   * - Function
     - Ratio
     - Taps
     - Implementation
     - Thread cycles per call
     - MHz
   * - ``src_ds_3_72t``
     - 1/3
     - 72
     - xcore-200 scalar
     - 237
     - 3.80
   * - ``src_ds_3_72t``
     - 1/3
     - 72
     - XS3 scalar
     - 237
     - 3.80
   * - ``src_ds_3_72t``
     - 1/3
     - 72
     - XS3 VPU
     - 132
     - 2.12
   * - ``src_us_3_72t``
     - 3
     - 72
     - xcore-200 scalar
     - 222
     - 3.56
   * - ``src_us_3_72t``
     - 3
     - 72
     - XS3 scalar
     - 222
     - 3.56
   * - ``src_us_3_72t``
     - 3
     - 72
     - XS3 VPU
     - 114
     - 1.83
   * - ``src_ds_3_96t``
     - 1/3
     - 96
     - XS3 VPU
     - 147
     - 2.36
   * - ``src_us_3_96t``
     - 3
     - 96
     - XS3 VPU
     - 125
     - 2.00
   * - ``src_ds_2_3_96t``
     - 2/3
     - 96
     - XS3 VPU
     - 154
     - 2.47
   * - ``src_us_3_2_96t``
     - 3/2
     - 96
     - XS3 VPU
     - 142
     - 2.28
   * - ``src_ds_2_3_48t``
     - 2/3
     - 48
     - XS3 VPU
     - 115
     - 1.84
   * - ``src_us_3_2_48t``
     - 3/2
     - 48
     - XS3 VPU
     - 118
     - 1.89
