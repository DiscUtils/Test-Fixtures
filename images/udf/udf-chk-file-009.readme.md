# udf-chk-file-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-FILE-009 (descTag.tagIdent of the fileEntry of path /f1 (FE, tag 261) = le16 260.): descTag.tagIdent of the fileEntry of path /f1 (FE, tag 261) = le16 260. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FE-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads an entry whose tag names another kind.
