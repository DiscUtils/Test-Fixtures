# udf-2k-r250-metadata-no-bitmap

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

A metadata partition without a metadata bitmap file: its place in the partition map is 0xFFFFFFFF. The bitmap says which metadata blocks are free, and only a writer needs it. `udf-2k-r250-metadata` is the same with a bitmap.
