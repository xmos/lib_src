.. _fig_fixed_hifi_mhz:

.. list-table:: HiFi fixed ratio SRC usage per channel (MHz): Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 27 27

   * - Conversion
     - xcore-200
     - XS3
   * - 48 kHz to 16 kHz (``src_ds3``)
     - 6.09
     - 6.10
   * - 16 kHz to 48 kHz (``src_os3``)
     - 7.78
     - 7.78

.. list-table:: HiFi fixed ratio SRC thread cycles per 16 kHz frame: Scalar (xcore-200 and XS3)
   :header-rows: 1
   :width: 100%
   :widths: 46 18 18 18

   * - Functions
     - Calls per 16 kHz frame
     - xcore-200
     - XS3
   * - ``src_ds3_proc``
     - 1
     - 380
     - 381
   * - ``src_os3_input`` and ``src_os3_proc``
     - 1 and 3
     - 486
     - 486
