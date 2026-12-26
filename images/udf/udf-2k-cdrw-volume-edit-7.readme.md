# udf-2k-cdrw-volume-edit-7

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The map counts three sparing tables. The first two addresses both lead to a block that is no table; the third is good, and a reader should go on to it.
