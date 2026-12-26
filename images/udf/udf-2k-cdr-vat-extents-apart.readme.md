# udf-2k-cdr-vat-extents-apart

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

The virtual allocation table of this disk lies in three extents with other blocks between them, and the entry of the root is in the third. A reader has to take each block of the table through the extents of the table's own file entry. One that reads the table on from its first block, or only its first extent, does not find the root and shows nothing.
