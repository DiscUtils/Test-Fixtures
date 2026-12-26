# udf-2k-cdrw-volume-edit-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The partition map gives a size for the sparing table that is smaller than the table. Its entry still counts, and without it nothing can be opened.
