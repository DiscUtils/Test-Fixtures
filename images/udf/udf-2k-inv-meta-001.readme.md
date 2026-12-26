# udf-2k-inv-meta-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-001 (The metadata file entry and the metadata mirror file entry use short allocation descriptors (ICB tag flags bits 0-2 equal 0)): flags (ICB tag, bytes 16-35 of the EFE) of the extendedFileEntry of the metadata file entry (EFE) named by metadataFileLoc of the metadata partition map = le16 flags | 0x0001 (allocation type 1, long_ad). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the metadata file although its descriptors are of the wrong form, and shows the file `other`; or fails without trying the mirror.
