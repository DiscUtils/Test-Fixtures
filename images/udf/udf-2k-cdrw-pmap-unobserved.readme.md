# udf-2k-cdrw-pmap-unobserved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable, type1 (the file set on the sparable one); a free space bitmap.

One volume with a plain partition and a sparable one. A reader has to match each map to the descriptor with its number.
