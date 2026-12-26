# udf-2k-space-read-only-only-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap and a freed space bitmap.

The partition names a bitmap of freed blocks beside the usual one, both hold free blocks, and the integrity descriptor states no count. The free blocks are those of both bitmaps together. The driver opens the volume for reading only and counts none.
