# udf-2k-cdrw-volume-edit-10

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

The sparing table is there but its list is empty. A reader must then use every block where it is, although an old entry behind the count would move the root and the file.
