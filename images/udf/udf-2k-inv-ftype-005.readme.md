# udf-2k-inv-ftype-005

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FTYPE-005 (A file entry reached from a file identifier descriptor (an ordinary name in a directory) has a file type Linux reads: 0, 4, 5, 6, 7, 9, 10, 12, 0xF8, 0xF9, 0xFA, 0xFB or 0xFC, not 13 (stream directory)): icbTag.fileType of the extendedFileEntry of path /subject (EFE; the regular file of UDF-FTYPE-006) = 13. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FTYPE-005`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows a stream directory as a folder or a file of its own.
