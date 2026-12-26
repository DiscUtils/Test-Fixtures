# udf-2k-r150-inv-ea-029

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-029 (AttributeLength of an extended attribute is a multiple of 4): attrLength of the genericFormat of the file times attribute at EA offset 24 of path /dev0 = le32 34. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-029`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict rounds the length up to four, looks for the next attribute two bytes too far and finds no device number, or refuses the node for the length.
