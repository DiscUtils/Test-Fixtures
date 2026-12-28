# udf-2k-inv-vds-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-002 (A volume with unknown partition contents is not opened for writing): partitionContents.ident of the partitionDesc of the descriptor with tag identifier 5 at position 2 of the main volume descriptor sequence = bytes 2B 46 4F 4F 30 31 ('+FOO01'); partitionContents.ident of the partitionDesc of the descriptor with tag identifier 5 at position 2 of the reserve volume descriptor sequence = bytes 2B 46 4F 4F 30 31 ('+FOO01'). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens the volume for writing.
