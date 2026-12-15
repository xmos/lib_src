.. _fig_fixed_voice_mhz:

.. list-table:: Voice SRC usage per channel (MHz): Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 27 27

   * - Conversion
     - xcore-200
     - XS3
   * - 48 kHz to 16 kHz (``src_ff3_72t_ds``)
     - 3.80
     - 3.80
   * - 16 kHz to 48 kHz (``src_ff3_72t_us``)
     - 3.75
     - 3.75

.. list-table:: Voice SRC thread cycles per call: Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 18 18 18

   * - Function
     - Calls per 16 kHz sample
     - xcore-200
     - XS3
   * - ``src_ff3_72t_ds``
     - 1
     - 237
     - 237
   * - ``src_ff3_72t_us``
     - 1
     - 234
     - 234
