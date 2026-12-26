# udf-2k-inv-meta-011

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-011 (The descriptor tag location of a metadata, mirror or bitmap file entry equals the logical block number it is read from (metadataFileLoc, metadataMirrorFileLoc, metadataBitmapFileLoc)): descTag.tagLocation of the metadata file (EFE) named by metadataFileLoc of the metadata partition map of the base = le32 metadataFileLoc + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it takes the metadata file although its tag names another block, and shows the file `other`; or fails without trying the mirror.
