# udf-val-vat-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc whose last block is not the table's entry, as damaged or oddly closed discs have it. A reader has to look a few blocks back.
