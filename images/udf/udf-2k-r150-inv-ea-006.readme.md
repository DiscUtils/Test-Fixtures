# udf-2k-r150-inv-ea-006

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-006 (The extended attribute header descriptor at the start of the extended attribute space carries tag identifier 262 (TAG_IDENT_EAHD)): descTag.tagIdent of the extendedAttrHeaderDesc of the file entry of path /dev0 = le16 0. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-006`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the device with the numbers 0, 0.
