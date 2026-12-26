# udf-2k-pmap-refs

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, type1 (the file set on the type1 one); a free space bitmap.

Two plain partitions, the second 1024 blocks behind the first, and two files whose entries lie at the same block number, one in each. A reader has to take the partition number from the entry's address, and may not tell files apart by the block number alone.
