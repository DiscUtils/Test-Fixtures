# udf-2k-unalloctable

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

Free space kept in a table of extents instead of a bitmap, as the standard also allows. The driver has allocated and freed blocks in it, so its extents are not all of one type.
