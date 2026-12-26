# udf-2k-r150-cdr-vat-extent-vat-ro-2

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc after a file was deleted: its table entry is marked unused and nothing names it. Its name is still in the root with the deleted bit, and a second file, whose entry comes later in the table, must still open.
