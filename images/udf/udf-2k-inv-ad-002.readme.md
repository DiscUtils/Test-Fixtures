# udf-2k-inv-ad-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-002 (The allocation type in an ICB tag (flags bits 0-2) is 0 (short_ad), 1 (long_ad), 2 (ext_ad) or 3 (data in the ICB); the values 4 to 7 are reserved): flags of the extendedFileEntry of path /f (the file entry, EFE tag 266) = le16 (flags & ~0x0007) | 0x0004. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-002`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it gives a file of the reserved form 4 its size without data, or takes the area for descriptors, where the entry must be refused.
