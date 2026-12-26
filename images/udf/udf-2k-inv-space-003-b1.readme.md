# udf-2k-inv-space-003-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SPACE-003 (numOfBytes of a space bitmap descriptor is at least ceil(numOfBits / 8)): numOfBytes of the spaceBitmapDesc of partition 0 (the space bitmap descriptor (or unallocated space entry) of partition 0) = numOfBytes - 1; freeSpaceTable[0] (beyond the logicalVolIntegrityDesc fixed part of 80 bytes; 0xFFFFFFFF = unknown) of the genericDesc (the logical volume integrity descriptor, last of the integrity sequence) = le32 = 0xFFFFFFFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it counts the free blocks past the end of the bitmap.
