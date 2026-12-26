# udf-2k-r250-metadata-meta-unobserved-3

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps sparable, metadata (the file set on the metadata one); a free space bitmap.

A metadata partition that lies over a sparable one: the packet with the root directory has been moved, and only the sparing table says where. A reader that finds the metadata file but reads its blocks directly gets zeros. No writer at hand combines the two maps.
