# udf-2k-r260-bdr-meta-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.60 (minimum read 2.60, minimum write 2.60, maximum write 2.60) with 2048-byte blocks; partition maps type1, virtual, metadata (the file set on the virtual one); no free space map in the partition header.

A write-once volume with a metadata partition and a virtual one over the same blocks, which the standard forbids. A reader has to follow the map that the address names. Its integrity descriptor states 2.60 as the lowest revision that may read it, so a reader that stops at 2.50 refuses the whole volume; Linux reads it.
