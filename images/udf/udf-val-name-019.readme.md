# udf-val-name-019

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1; a free space bitmap.

The file set descriptor sits in an extent of two blocks that ends with a terminating descriptor, as the standard describes it. Most writers leave the terminator out, so readers are seldom tried with one. Its volume identifier is non-ASCII text whose length byte counts one byte more than is recorded, as NetBSD writes it.
