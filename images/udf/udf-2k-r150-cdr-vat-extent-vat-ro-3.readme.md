# udf-2k-r150-cdr-vat-extent-vat-ro-3

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The trailer of the table has its revision with the two bytes swapped, as a tool on a big-endian machine would write it. A reader that checks the revision there refuses a good table.
