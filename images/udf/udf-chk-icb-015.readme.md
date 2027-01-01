# udf-chk-icb-015

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-ICB-015 (icbTag.fileType of the extendedFileEntry of path /subject = 0x0E.): icbTag.fileType of the extendedFileEntry of path /subject = 0x0E. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FTYPE-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it opens an object of the reserved type 14 as a plain file.
