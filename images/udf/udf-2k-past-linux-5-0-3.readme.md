# udf-2k-past-linux-5-0-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The hole at the end of a file is rounded up to whole blocks, as Linux up to 5.0 did when a file grew. The size tells where the file ends.
