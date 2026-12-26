# udf-2k-r150-cdr-vat-extent-vat-ro

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A disc of several sessions: the table's trailer names the block of the table before it. A reader must use the newest one.
