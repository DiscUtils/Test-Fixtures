# udf-2k-inv-meta-019

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-019 (The metadata bitmap file has no allocation descriptor of type not allocated, holds one bit per block of the metadata partition, and its space bitmap descriptor has tag location equal to its first block and a CRC length of 0 or 8): descTag.tagLocation of the metadata bitmap file (its first data block, a space bitmap descriptor) = le32 its block number + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for a bitmap whose tag names another block. Linux does not show this, so only the standard speaks for the right answer.
