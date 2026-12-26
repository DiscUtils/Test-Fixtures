# udf-2k-past-linux-5-17-open-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Two files whose lists of pieces were damaged by Linux up to 5.17: a piece with a far too long length, and a list with a length below zero. The size of each file is still right.
