# udf-2k-cdrw-r150-inv-sparing-007

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-SPARING-007 (A sparing table's descriptor tag checksum and descriptor CRC are correct): descTag.descCRC of the sparingTable of the sparing table 0 = DescriptorCRC ^ 0x0001 (le16); descTag.tagChecksum of the sparingTable of the sparing table 0 = (tagChecksum - (descCRC & 0xFF) + ((descCRC ^ 0x0001) & 0xFF)) & 0xFF. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it uses a table whose checksum is wrong and gives other data, or fails without trying the second table.
