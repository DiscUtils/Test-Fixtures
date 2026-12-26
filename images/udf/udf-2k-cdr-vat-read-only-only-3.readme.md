# udf-2k-cdr-vat-read-only-only-3

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The allocation table names an earlier one, as each new session on a disc does. A reader uses the last table and needs the link only to see older states.
