# udf-2k-past-mkudffs-2-0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The partition's length is no multiple of 8, so the last byte of the map of free blocks has bits that stand for nothing. A reader should not count them.
