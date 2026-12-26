# udf-2k-inv-meta-010-b1

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-010 (The ICB tag file type of the metadata file entry is 250, of the metadata mirror file entry 251 and of the metadata bitmap file entry 252): icbTag.fileType of the metadata file (EFE) named by metadataFileLoc of the metadata partition map of the base = 0x05 (regular file). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader refuses the volume for the file type of its metadata file.
