# udf-2k-space-unalloctable-inv-space-039

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space table.

Break of UDF-INV-SPACE-039 (Every extent of the unallocated space table lies inside the partition: its extPosition plus its length in blocks is at most the partitionLength of the partition descriptor): short_ad[0].extPosition of the allocation descriptors of the unallocated space entry of partition 0 = partitionLength - ((extLength & 0x3FFFFFFF) / logicalBlockSize) + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume, as its table of free space names blocks behind the partition. Linux is partly wrong: the number of free blocks counts some that the partition does not have; names and data are right.
