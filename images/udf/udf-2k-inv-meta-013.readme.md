# udf-2k-inv-meta-013

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-013 (The descriptor tag identifier of a metadata, mirror or bitmap file entry is 261 (file entry) or 266 (extended file entry)): descTag.tagIdent of the metadata file (EFE) named by metadataFileLoc of the metadata partition map of the base = le16 256 (file set descriptor identifier). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads descriptors from a block that is no entry, or fails without trying the mirror.
