# udf-2k-inv-ad-016

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-016 (The allocation type in bits 0-2 of the ICB tag flags of a file entry or extended file entry is 0 (short_ad), 1 (long_ad) or 3 (in-ICB); 2 (ext_ad) and 4-7 are not used by UDF): icbTag.flags of the extendedFileEntry of path /f = (flags & ~0x0007) | 0x0002. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-016`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes extended descriptors for short or long ones, or gives the size without data.
