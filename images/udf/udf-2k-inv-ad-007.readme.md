# udf-2k-inv-ad-007

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-007 (The partitionReferenceNum of a long_ad extent location is smaller than the number of partitions of the logical volume): extLocation.partitionReferenceNum of the long_ad (the first allocation descriptor of path /f) = le16 number of partition maps of the logical volume. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-007`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the only partition there is for partition 1 and returns data that the address does not name.
