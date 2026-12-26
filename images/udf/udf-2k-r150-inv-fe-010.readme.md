# udf-2k-r150-inv-fe-010

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FE-010 (The partitionReferenceNum of an entry's ICB location is less than the number of partitions of the logical volume): icb.extLocation.partitionReferenceNum of the fileIdentDesc of name f1 in directory / (icb long_ad of the FID) = le16 number of partitions of the logical volume. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FE-010`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the only partition there is for partition 1 and opens an entry that the name does not lead to.
