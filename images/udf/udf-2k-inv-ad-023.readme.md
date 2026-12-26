# udf-2k-inv-ad-023

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-AD-023 (On a volume with a metadata partition map, the extent a type-3 long_ad names is in the same partition as the descriptor that holds the type-3 descriptor): extLength of the long_ad 0 of allocation descriptors of the file entry of path /file = le32 0xC0000000 | blockSize (0xC0000800; base 4096). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it looks for the next list in the partition of the file's entry, not in the one that its address names.
