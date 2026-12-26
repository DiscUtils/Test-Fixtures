# udf-512-inv-ad-022

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-022 (The length of a type-3 extent (continuation of allocation descriptors) is at most one logical block): extLength of the short_ad 36 of allocation descriptors of the file entry of path /a = le32 0xC0000000 | (2 * blockSize) (0xC0000400). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-022`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader refuses the file as the next list's length is no whole block.
