# udf-2k-inv-lvid-005-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-LVID-005 (The LVID's numOfPartitions and lengthOfImpUse leave the whole LVID inside one logical block: each is below the block size and 80 + 8 * numOfPartitions + lengthOfImpUse is at most the block size): lengthOfImpUse of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 0xFFFFFFFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the integrity descriptor although its lengths lead past the block's end, and writes to the volume.
