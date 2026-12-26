# udf-2k-inv-meta-031-b0

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata (the file set on the metadata one); a free space bitmap.

Break of UDF-INV-META-031 (metadataBitmapFileLoc is 0xFFFFFFFF or names the file entry of a bitmap file (file type 252) whose data is a valid space bitmap descriptor): tagIdent of the spaceBitmapDesc of the metadata bitmap file (first block of its data) = le16 0x0000. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Linux takes it. A reader that is too strict refuses the volume for a bitmap that reading does not need. Linux does not show this, so only the standard speaks for the right answer.
