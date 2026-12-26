# udf-2k-inv-lvid-014

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-LVID-014 (A nextIntegrityExt of an LVID points to a block higher than the LVID's own block): nextIntegrityExt.extLength of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 block size (one block); nextIntegrityExt.extLocation of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 X - 1 (X is the block of the LVID). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume, as there is no descriptor where the integrity descriptor names a next one.
