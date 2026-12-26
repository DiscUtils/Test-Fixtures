# udf-512-200-blocks

**Facts** (generated from the build log and the tally): a 100 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

A disk too small to have a block 256, where a reader usually looks first. Its only anchor is in the last block, and the driver finds it there after it has logged the failed read.
