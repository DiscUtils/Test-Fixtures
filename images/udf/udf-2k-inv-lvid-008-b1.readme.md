# udf-2k-inv-lvid-008-b1

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 0.00, minimum write 0.00, maximum write 0.01) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-LVID-008 (The LVID's numOfPartitions equals the number of partition maps of the logical volume descriptor (numPartitionMaps), so the freeSpaceTable and sizeTable hold one entry per partition): numOfPartitions of the logicalVolIntegrityDesc of the logical volume integrity descriptor = le32 numOfPartitions - 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it looks for the integrity descriptor's own use one partition too late.
