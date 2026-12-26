# udf-2k-r150-cdrw-objects-edit-open

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable, type1 (the file set on the sparable one); a free space bitmap.

A file on a rewritable disc with one block in a replaced packet and one outside it. A reader has to look at the sparing table for each block.
