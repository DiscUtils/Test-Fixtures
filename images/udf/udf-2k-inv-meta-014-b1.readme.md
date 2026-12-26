# udf-2k-inv-meta-014-b1

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-014 (The metadata, mirror and bitmap file entries describe at least one allocation descriptor, and the extended attribute and allocation descriptor areas lie inside the logical block): lengthAllocDescs of the metadata file (EFE) named by metadataFileLoc of the metadata partition map of the base = le32 block size + 8. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the descriptors past the block and shows the file `other`, or fails without trying the mirror.
