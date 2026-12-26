# udf-2k-inv-ad-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-AD-001 (A file entry whose allocation type is 3 (data in the ICB) has lengthAllocDescs equal to informationLength): informationLength of the extendedFileEntry of path /f (the file entry, EFE tag 266) = le64 lengthAllocDescs + 1. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-AD-001`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads 101 bytes from the entry, one past what is recorded, and says nothing.
