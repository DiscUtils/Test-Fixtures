# udf-2k-cdrw-r150-inv-vds-052

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps unknown; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VDS-052: partIdent of the udfPartitionMap2 of partition map 0 of the LVD = 0x2B ('+' in place of '*'); partIdent of the udfPartitionMap2 of partition map 0 of the LVD of the reserve volume descriptor sequence = 0x2B ('+' in place of '*'). The mistake it shows: takes a map of an unknown kind for a plain one.

Break of UDF-INV-VDS-052 (The identifier of a type 2 partition map is '*UDF Virtual Partition', '*UDF Sparable Partition' or '*UDF Metadata Partition'): partIdent of the udfPartitionMap2 of partition map 0 of the LVD = 0x2B ('+' in place of '*'); partIdent of the udfPartitionMap2 of partition map 0 of the LVD of the reserve volume descriptor sequence = 0x2B ('+' in place of '*'). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes a map of an unknown kind for a plain one.
