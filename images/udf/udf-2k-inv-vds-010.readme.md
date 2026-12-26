# udf-2k-inv-vds-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-010 (The main volume descriptor sequence holds a primary volume descriptor (tag identifier 1)): tagIdent of the primaryVolDesc of the descriptor with tag identifier 1 at position 0 of the main volume descriptor sequence = le16 9. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the rest of the main sequence although it has no primary volume descriptor, and shows the volume `Other` with the file `other`; or never tries the reserve one.
