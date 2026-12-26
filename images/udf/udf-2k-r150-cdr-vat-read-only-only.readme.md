# udf-2k-r150-cdr-vat-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The table as the packet writing tool wrudf stores it, inside a file entry without an extended attribute. It is one of the few forms of the 1.50 table that the Linux driver reads.
