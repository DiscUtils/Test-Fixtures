# udf-2k-inv-pmap-042-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-042 (The space bitmap descriptor named by the unallocated space bitmap extent has tag identifier 264, a valid tag checksum and descriptor CRC, and a tag location equal to the block it sits in): descTag.tagIdentifier of the spaceBitmapDesc of partition 0 (the space bitmap descriptor named by unallocSpaceBitmap) = le16 263. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it counts the free blocks from a block that is no bitmap, or refuses the volume.
