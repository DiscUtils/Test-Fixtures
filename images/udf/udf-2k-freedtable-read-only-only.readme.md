# udf-2k-freedtable-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a freed space table.

The partition names a table of freed blocks in place of the usual free space map. A reader can ignore it; a writer has to know that such blocks are not ready for use.
