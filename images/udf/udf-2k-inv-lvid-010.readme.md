# udf-2k-inv-lvid-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-LVID-010 (A partition that is not virtual, pseudo-overwritable or read-only has a real count in its freeSpaceTable entry, not the 'unknown' value 0xFFFFFFFF): freeSpaceTable[0] of the genericDesc of the last LVID of the integrity sequence = le32 0xFFFFFFFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows 4294967295 free blocks.
