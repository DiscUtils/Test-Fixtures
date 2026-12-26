# udf-2k-worm-read-only-only

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A write-once medium with a free space bitmap instead of a virtual partition. The access type alone tells a reader not to write.
