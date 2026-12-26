# udf-2k-inv-meta-012

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-012 (The uniqueID of the metadata, mirror and bitmap file entries is zero): uniqueID of the metadata file (EFE) named by metadataFileLoc of the metadata partition map of the base = le64 1 (EFE offset; an FE has it at 160). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the metadata file for its number.
