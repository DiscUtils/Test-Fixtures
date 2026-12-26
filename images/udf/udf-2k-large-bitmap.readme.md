# udf-2k-large-bitmap

**Facts** (generated from the build log and the tally): a 40 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A volume so large that its map of free blocks fills more than one block. A reader that stops at the first counts too few. The integrity descriptor states no count of free blocks, so the count comes from the map.
