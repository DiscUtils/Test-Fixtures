# udf-2k-inv-tag-008

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-TAG-008: descCRCLength of the fileSetDesc of the file set descriptor = le16 497. The mistake it shows: computes the checksum past what the descriptor may cover. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-TAG-008 (A descriptor's descCRCLength does not exceed the bytes available to it in its block, except a space bitmap descriptor, which may span blocks: its descCRCLength is at most min(24 + numOfBytes - 16, 65535) (UDF 2.60 2.2.1.2, 2.3.8.1), as in UDF-SPACE-011.): descCRCLength of the fileSetDesc of the file set descriptor = le16 497. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it computes the checksum past what the descriptor may cover.
