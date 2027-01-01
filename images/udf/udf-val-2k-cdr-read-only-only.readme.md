# udf-val-2k-cdr-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc as mkudffs leaves it: the root is reached through the virtual allocation table, whose entry is the last block. A reader has to find that table from the end of the disk before it can read anything. The driver opens such a volume for reading only.
