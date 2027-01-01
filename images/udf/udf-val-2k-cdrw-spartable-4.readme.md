# udf-val-2k-cdrw-spartable-4

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A sparable partition with four sparing tables, the most that the partition map has room for; the usual number is two (`udf-val-sparing-001`). All are sound and say the same. They move the packet that holds the start of a file into the spare area, and its old place has other text, so a reader that finds no table, or passes over them, shows that text.
