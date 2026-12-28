# udf-2k-inv-pmap-020

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-020 (A volume with unknown partition contents is not opened for writing): partitionContents.ident (regid ident, after its flags byte; '+CD001' then 17 zero bytes) of the partitionDesc of the main volume descriptor sequence (tag identifier 5) = hex 2b43443030310000000000000000000000000000000000; partitionContents.ident (regid ident, after its flags byte; '+CD001' then 17 zero bytes) of the partitionDesc of the reserve volume descriptor sequence (tag identifier 5) = hex 2b43443030310000000000000000000000000000000000. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens the volume for writing.
