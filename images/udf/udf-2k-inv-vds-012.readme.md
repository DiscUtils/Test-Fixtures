# udf-2k-inv-vds-012

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-012 (The reserve volume descriptor sequence repeats the descriptors of the main sequence (the same logical volume descriptor and partition descriptor contents)): logicalVolIdent of the logicalVolDesc of the descriptor with tag identifier 6 at position 1 of the reserve volume descriptor sequence = byte 0x58 ('X', the first character after the compression id at 84). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the volume's name from the reserve sequence. Linux does not show this, so only the standard speaks for the right answer.
