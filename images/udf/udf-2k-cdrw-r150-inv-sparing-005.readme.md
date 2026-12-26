# udf-2k-cdrw-r150-inv-sparing-005

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-SPARING-005 (The sparingIdent of a sparing table is the identifier '*UDF Sparing Table'): sparingIdent of the sparingTable of the sparing table 0 = 0x58 ('X' in place of 'U', the 2nd identifier byte). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it uses a table whose name is wrong and gives other data, or fails without trying the second table.
