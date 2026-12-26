# udf-2k-r150-cdr-vat-refuses-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The table's file entry has the extended attribute that 1.50 asks for, and the table behind it. This is the form that the standard describes, and the driver here cannot read it.
