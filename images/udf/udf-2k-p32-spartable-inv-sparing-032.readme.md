# udf-2k-p32-spartable-inv-sparing-032

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable, type1 (the file set on the sparable one); a free space bitmap.

Break of UDF-INV-SPARING-032 (partitionNum of a sparable partition map names a partition descriptor whose number no other type 1 or sparable partition map uses): partitionNum of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the main volume descriptor sequence = le16 1; partitionNum of the sparablePartitionMap of partition map 0 of the logical volume descriptor of the reserve volume descriptor sequence = le16 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it looks for the partition by the number in its map, not by the map's place, and finds none.
