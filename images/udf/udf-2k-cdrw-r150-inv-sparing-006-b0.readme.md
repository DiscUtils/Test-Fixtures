# udf-2k-cdrw-r150-inv-sparing-006-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-SPARING-006 (A sparing table's descriptor tag has TagIdentifier 0 and a TagLocation equal to its own sector): descTag of the sparingTable of the sparing table 0 = 1 (le16). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it uses a table whose tag names a kind and gives other data, or fails without trying the second table.
