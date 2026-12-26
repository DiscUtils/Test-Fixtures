# udf-2k-r250-metadata-meta-unobserved

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

The metadata partition has unusual units for its allocation: 1 block, and an alignment of 0. UDF asks for at least 32 blocks, and only a writer uses the two values. A reader that rounds or divides by the alignment fails on the 0.
