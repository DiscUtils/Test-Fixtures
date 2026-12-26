# udf-2k-r150-inv-ea-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-010 (Each extended attribute's attrLength is at least 12 and does not exceed the bytes left in the extended attribute space from the attribute's start (offset + attrLength <= lengthExtendedAttr)): attrLength of the genericFormat of the deviceSpec attribute at EA offset 24 of path /dev0 = le32 57. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-010`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the attribute past the end of the area.
