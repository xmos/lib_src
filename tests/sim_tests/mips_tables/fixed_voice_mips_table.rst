.. _fig_fixed_voice_mhz:

.. list-table:: Voice SRC usage per channel (MHz): Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 27 27

   * - Conversion
     - xcore-200
     - XS3
   * - 48 kHz to 16 kHz (``src_ds3_voice``)
     - 4.13
     - 4.13
   * - 16 kHz to 48 kHz (``src_us3_voice``)
     - 3.89
     - 3.88

.. list-table:: Voice SRC thread cycles per call: Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 18 18 18

   * - Function
     - Calls per 16 kHz sample
     - xcore-200
     - XS3
   * - ``src_ds3_voice_add_sample``
     - 2
     - 83
     - 84
   * - ``src_ds3_voice_add_final_sample``
     - 1
     - 92
     - 90
   * - ``src_us3_voice_input_sample``
     - 1
     - 91
     - 92
   * - ``src_us3_voice_get_next_sample``
     - 2
     - 76
     - 75
