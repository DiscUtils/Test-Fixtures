# udf-2k-ad-short-r150-inv-fid-005-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-FID-005 (Every file identifier descriptor lies wholly inside the directory's informationLength: its 38-byte fixed part and its padded entry length both end at or before it): informationLength of the fileEntry of path / (FE) = le64 190 (was 212). Paths are those of the base in the record; here they lie under `/cases/UDF-INV-FID-005`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it reads the last entry from the bytes behind the directory's end, or never ends the listing, as Linux 7.3.
