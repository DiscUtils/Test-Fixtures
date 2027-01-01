# udf-chk-lvid-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-LVID-009 (integrityType of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 2.): integrityType of the logicalVolIntegrityDesc of the last LVID of the integrity sequence = le32 2. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume, as the integrity type is none that is defined.
