# udf-2k-cdr-ro-pmap-ro

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps virtual, type1 (the file set on the virtual one); no free space map in the partition header.

The virtual partition stands before the plain one it is built on. A reader that expects the plain one first loads the table from the wrong place.
