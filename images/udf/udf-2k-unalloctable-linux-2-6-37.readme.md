# udf-2k-unalloctable-linux-2-6-37

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The same list of free extents after Linux 2.6.37, which leaves the version 0 in its tag. The driver of today refuses the whole volume for it, and a reader that does not check the version shows the file.
