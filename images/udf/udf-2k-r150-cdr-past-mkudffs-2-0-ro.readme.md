# udf-2k-r150-cdr-past-mkudffs-2-0-ro

**Facts** (generated from the build log and the tally): a 600 KiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

A write-once disc from mkudffs 2.0, which left out the extended attribute that 1.50 asks for in the table's file entry. That is why today's driver can read it, unlike the discs of later versions.
