# udf-2k-cdr-objects-edit-read-only-only-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The allocation table of a write-once disc has a name in the root directory, hidden, as the standard asks for. A reader should not show the name, and should not fail on it.
