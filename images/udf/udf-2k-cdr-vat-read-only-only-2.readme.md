# udf-2k-cdr-vat-read-only-only-2

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The allocation table is too long for its file entry and lies in three blocks of its own. The root directory is found through the last of them, so a reader that loads only the first block cannot begin.
