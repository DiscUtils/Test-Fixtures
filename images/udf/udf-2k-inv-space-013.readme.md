# udf-2k-inv-space-013

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SPACE-013 (The space bitmap's numOfBits is at least the partition length, so the bitmap covers every block of the partition): numOfBits of the spaceBitmapDesc of partition 0 (the space bitmap descriptor the block at phd.unallocSpaceBitmap extPosition of the base) = le32 = the base's numOfBits - 8 (numOfBytes unchanged). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the last 8 blocks of the partition from bits that the bitmap no longer counts.
