# udf-2k-unalloctable-volume-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

The table of free space lists several separate pieces. A reader that takes the first for the whole reports too little.
