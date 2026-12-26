# udf-2k-inv-ftype-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FTYPE-001 (The icbTag fileType of a file entry or extended file entry that a directory entry reaches is 0, 4, 5, 6, 7, 9, 10, 12, 13 or 248 to 252; the values 1, 2, 3, 8 and 11 (entry kinds of other descriptors), 14 to 247 and 253 to 255 do not occur): icbTag.fileType of the extendedFileEntry of path /subject = 0x0E. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FTYPE-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens an object of the reserved type 14 as a plain file.
