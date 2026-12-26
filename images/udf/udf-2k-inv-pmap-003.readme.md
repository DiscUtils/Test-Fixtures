# udf-2k-inv-pmap-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-PMAP-003 (Every partition map in the logical volume descriptor has partitionMapLength of at least 2 (the length of its generic header)): partitionMapLength of the genericPartitionMap (partition map 0 of logicalVolDesc (the descriptor with tag identifier 6 of the main volume descriptor sequence)) = 0; partitionMapLength of the genericPartitionMap (partition map 0 of logicalVolDesc (the descriptor with tag identifier 6 of the reserve volume descriptor sequence)) = 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it stays at the same map for ever.
