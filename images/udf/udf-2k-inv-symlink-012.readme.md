# udf-2k-inv-symlink-012

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-SYMLINK-012 (A symlink informationLength equals the summed sizes of its path components (4 bytes each plus identifier bytes) and, for data stored in the ICB, equals lengthAllocDescs): informationLength of the extendedFileEntry of the file entry of path /subject = le64 0; objectSize of the extendedFileEntry of the file entry of path /subject = le64 0. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-SYMLINK-012`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows a link to nothing.
