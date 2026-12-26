# udf-2k-r150-inv-ea-065

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-065 (An extended attribute's attrSubtype is the subtype registered for its attrType (1 for the attributes of ECMA-167 14.10 and for the device specification attribute), so a lookup by type and subtype finds it): attrSubtype of the genericFormat of the deviceSpec attribute at EA offset 24 of path /dev0 = 02. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-065`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the device numbers from an attribute of subtype 2.
