# udf-2k-cdr-vat-unobserved

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

An allocation table over two blocks, with an entry in use at the edge between them. A reader that places the second block wrongly finds another block.
