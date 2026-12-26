# udf-2k-cdrw-r150-inv-sparing-002-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-SPARING-002: packetLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the main volume descriptor sequence = 0; packetLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the reserve volume descriptor sequence = 0. The mistake it shows: divides by a packet length of 0. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-SPARING-002 (The packetLength of a sparable partition map is a power of two): packetLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the main volume descriptor sequence = 0; packetLength of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the reserve volume descriptor sequence = 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it divides by a packet length of 0.
