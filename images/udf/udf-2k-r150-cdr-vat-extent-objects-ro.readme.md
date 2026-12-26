# udf-2k-r150-cdr-vat-extent-objects-ro

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

Files on a write-once disc as a BSD system stores them: a small one inside its file entry and a larger one with a long descriptor that names the physical partition. The file entries are found through the table and the data without it.
