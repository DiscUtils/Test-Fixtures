# udf-2k-inv-lvid-006

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-LVID-006 (The LVID's tag is valid: tagChecksum is the byte sum of tag bytes 0-3 and 5-15 modulo 256, descCRC is the CRC-ITU-T of the descCRCLength bytes after the tag (descCRCLength + 16 at most the block size), and tagLocation is the descriptor's own logical block number; except that the descCRC of an LVID left open by Linux v2.6.30 to v5.0 may not match its body (UDF-LVID-095)): descTag.tagLocation of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 (tagLocation + 1). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the counts from a descriptor whose tag names another block, and writes to the volume.
