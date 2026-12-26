# udf-2k-inv-ea-013-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-EA-013 (A file entry whose ICB tag file type is block device (6) or character device (7) holds a device specification extended attribute (type 12, subtype 1) in its extended attribute space): attrType of the deviceSpec in the extended attributes of the extended file entry of path /node (character device node) = le32 13. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-013`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows a node with device numbers 0:0.
