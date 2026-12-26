# udf-2k-inv-ea-033

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-033 (A Device Specification extended attribute's impUseLength plus 24 does not exceed its attrLength): impUseLength of the deviceSpec of path P (character device node), EA-space offset 24 = le32 attrLength - 23. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-033`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the attribute's use past its end. Linux does not show this, so only the standard speaks for the right answer.
