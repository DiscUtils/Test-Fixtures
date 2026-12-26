# udf-2k-freedtable-past-linux-2-6-12-ro

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a freed space table.

A volume that keeps freed blocks in a list of their own, apart from the free ones. Freed blocks are not free yet, so a reader that adds the two lists shows too much room.
