# udf-2k-inv-ad-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-009 (The lengthAllocDescs of a file entry (short_ad or long_ad) is a whole multiple of the descriptor size (8 or 16 bytes)): lengthAllocDescs of the extendedFileEntry of path /f (the file entry, EFE tag 266) = le32 12; descTag.descCRCLength of the extendedFileEntry of path /f (the file entry, EFE tag 266) = le16 212. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-009`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader refuses the file for an area that is no whole number of descriptors.
