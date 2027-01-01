# udf-chk-ea-027

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

UDF-CHK-EA-027 (headerChecksum of the freeEaSpace of path /f (EA-space offset 24 + 48) = le16 headerChecksum + 1.): headerChecksum of the freeEaSpace of path /f (EA-space offset 24 + 48) = le16 headerChecksum + 1. Paths are those of the base in the record; here they lie under `/cases/UDF-INV-EA-041`. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it shows an attribute whose header checksum is wrong; NetBSD gives an error for it (udf_subr.c:2339). Linux does not show this, so only the standard speaks for the right answer.
