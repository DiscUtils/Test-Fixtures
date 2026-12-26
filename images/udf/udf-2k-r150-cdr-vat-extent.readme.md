# udf-2k-r150-cdr-vat-extent

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once volume of UDF 1.50 whose virtual allocation table lies in an extent. mkudffs puts the table into its file entry behind an extended attribute, where the driver misreads it; the field editor moves it out and adds a file that is reached through the third entry of the table. The driver opens it read-only only.
