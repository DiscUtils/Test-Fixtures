# udf-2k-space-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap and a free space table.

The partition names both a table and a bitmap of free space, which the standard does not allow. A reader does not care; the driver will not write.
