# udf-2k-space-unalloctable-inv-block-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

Break of UDF-INV-BLOCK-003 (No extent of an allocation descriptor is longer than 2^30-1 rounded down to a multiple of the logical block size (0x3FFFFE00 at 512-byte blocks, 0x3FFFF800 at 2048-byte blocks)): extLength of the short_ad (first) of the unallocSpaceEntry of partition 0 (allocation descriptors, from byte 40 of the entry) = le32 0x7FFFFFFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it adds a length of nearly 2^30 bytes to the free space.
