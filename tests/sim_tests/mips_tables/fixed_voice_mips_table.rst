.. _fig_fixed_voice_mhz:

.. list-table:: Voice SRC usage per channel (MHz): Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 27 27

   * - Conversion
     - xcore-200
     - XS3
   * - 48 kHz to 16 kHz (``src_ds_3_72t``)
     - 3.80
     - 3.78
   * - 16 kHz to 48 kHz (``src_us_3_72t``)
     - 3.56
     - 3.56

.. list-table:: Voice SRC thread cycles per call: Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 18 18 18

   * - Function
     - Calls per 16 kHz sample
     - xcore-200
     - XS3
   * - ``src_ds_3_72t``
     - 1
     - 237
     - 236
   * - ``src_us_3_72t``
     - 1
     - 222
     - 222

.. _fig_fixed_vpu_mhz:

.. list-table:: Voice SRC usage per channel (MHz): XS3 VPU
   :header-rows: 1
   :width: 100%
   :widths: 34 30 18 18

   * - Function
     - Conversion
     - Thread cycles per call
     - MHz
   * - ``src_ds_3_72t``
     - 48 kHz to 16 kHz
     - 132
     - 2.12
   * - ``src_us_3_72t``
     - 16 kHz to 48 kHz
     - 114
     - 1.83
   * - ``src_ds_3_96t``
     - 48 kHz to 16 kHz
     - 147
     - 2.36
   * - ``src_us_3_96t``
     - 16 kHz to 48 kHz
     - 125
     - 2.00
   * - ``src_ds_2_3_96t``
     - 48 kHz to 32 kHz
     - 154
     - 2.47
   * - ``src_us_3_2_96t``
     - 32 kHz to 48 kHz
     - 142
     - 2.28
