# udf-2k-pmap-unobserved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, type1 (the file set on the type1 one); a free space bitmap.

A volume with two plain partitions that start at different places. A reader has to bind each map to the descriptor with its number.
