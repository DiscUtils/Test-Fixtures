# udf-2k-inv-vds-011-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; no free space map in the partition header.

Break of UDF-INV-VDS-011 (A volume descriptor sequence holds a logical volume descriptor (tag identifier 6) and a partition descriptor (tag identifier 5)): tagIdent of the partitionDesc of the descriptor with tag identifier 5 at position 2 of the main volume descriptor sequence = le16 9. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the missing partition descriptor from the reserve sequence and mounts.
