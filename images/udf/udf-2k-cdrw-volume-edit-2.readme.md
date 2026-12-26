# udf-2k-cdrw-volume-edit-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The partition map says that there are no sparing tables at all. The tables are still on the disk and would move the root and the file to empty blocks, so a reader that loads them all the same finds nothing.
