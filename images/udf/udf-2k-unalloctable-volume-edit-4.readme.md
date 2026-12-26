# udf-2k-unalloctable-volume-edit-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The table of free space goes on in a second block. A reader that stops at the first reports too little free space. The integrity descriptor states no count of free blocks, so a reader has to read the whole table.
