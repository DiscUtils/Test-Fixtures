# udf-2k-r150-inv-ea-007

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-007 (The tagLocation of the extended attribute header descriptor equals the logical block number of the ICB that holds the extended attribute space): descTag.tagLocation of the extendedAttrHeaderDesc of the file entry of path /dev0 = le32 (logical block number of the FE of /dev0 + 1). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-007`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader shows the device with the numbers 0, 0.
