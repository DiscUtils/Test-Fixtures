# udf-2k-r150-inv-ea-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-009 (Every extended attribute's attrLength is at least 12, the size of the generic attribute header): attrLength of the genericFormat of the inserted attribute at EA offset 24 of path /dev0 = le32 8. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-009`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it steps by the size of the attribute's type, not by its length, and shows device numbers where the driver has none.
