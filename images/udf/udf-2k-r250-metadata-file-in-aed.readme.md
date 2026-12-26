# udf-2k-r250-metadata-file-in-aed

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

A volume with a metadata partition whose file lies on the disk in an unusual way. The list of its own extents goes on in another block, so a reader that takes only the first ones cannot reach the root.
