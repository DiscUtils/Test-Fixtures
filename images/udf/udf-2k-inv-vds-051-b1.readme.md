# udf-2k-inv-vds-051-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-VDS-051 (Each partition map of the LVD has type 1 with partitionMapLength 6, or type 2 with partitionMapLength 64): partitionMapLength of the genericPartitionMap of partition map 0 of the LVD = 4; partitionMapLength of the genericPartitionMap of partition map 0 of the LVD of the reserve volume descriptor sequence = 4. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for the map's length.
