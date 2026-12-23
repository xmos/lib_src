.. list-table:: Incremental XS3 memory usage by API profile (bytes)
   :header-rows: 1
   :width: 100%
   :widths: 40 15 15 15 15

   * - API profile
     - Code
     - Stack
     - Library data
     - Total
   * - Voice SRC, factor of 3, 72 taps (scalar)
     - 720
     - 64
     - 584
     - 1368
   * - Voice SRC, factor of 3, 72 taps (VPU)
     - 496
     - 80
     - 584
     - 1160
   * - Voice SRC, factor of 3, 96 taps (VPU)
     - 512
     - 80
     - 776
     - 1368
   * - Voice SRC, factor of 3/2, 96 taps (VPU)
     - 816
     - 80
     - 776
     - 1672
   * - Voice SRC, factor of 3/2, 48 taps (VPU)
     - 688
     - 80
     - 392
     - 1160
