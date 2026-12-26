# udf-2k-inv-ftype-015-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FTYPE-015 (A symlink whose path data is not in the ICB has its first block mapped by its allocation descriptors (a recorded and allocated extent, type 0, covers file block 0)): extLength of the allocation descriptors of the file entry of path /subject (the symlink of UDF-FTYPE-013, extent form) = extLength | 0x80000000. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FTYPE-015`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows the link without a target; Linux 7.3 crashes here.
