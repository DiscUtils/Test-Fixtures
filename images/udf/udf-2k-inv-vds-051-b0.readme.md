# udf-2k-inv-vds-051-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps unknown; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VDS-051: partitionMapType of the genericPartitionMap of partition map 0 of the LVD = 3; partitionMapType of the genericPartitionMap of partition map 0 of the LVD of the reserve volume descriptor sequence = 3. The mistake it shows: takes a map of the unknown type 3 for one of type 1.

Break of UDF-INV-VDS-051 (Each partition map of the LVD has type 1 with partitionMapLength 6, or type 2 with partitionMapLength 64): partitionMapType of the genericPartitionMap of partition map 0 of the LVD = 3; partitionMapType of the genericPartitionMap of partition map 0 of the LVD of the reserve volume descriptor sequence = 3. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes a map of the unknown type 3 for one of type 1.
