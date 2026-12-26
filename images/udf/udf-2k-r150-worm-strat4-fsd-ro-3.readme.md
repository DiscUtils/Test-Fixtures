# udf-2k-r150-worm-strat4-fsd-ro-3

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A write-once volume with two file set descriptors, only one of which counts. The second replaces the first and lies right behind it in the same extent, without a link between them.
