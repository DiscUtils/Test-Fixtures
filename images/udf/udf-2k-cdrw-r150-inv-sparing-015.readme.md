# udf-2k-cdrw-r150-inv-sparing-015

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

Break of UDF-INV-SPARING-015 (The partitionMapLength of a sparable partition map is 64 and holds the N_ST sparing table locations): partitionMapLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the main volume descriptor sequence = 52; partitionMapLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the reserve volume descriptor sequence = 52. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for the map's length.
