# udf-2k-inv-tag-007

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-TAG-007: fileSetNum of the fileSetDesc of the file set descriptor = fileSetNum ^ 0x00000001. The mistake it shows: opens the volume but lists a tree or contents other than what the build wrote, or opens it with an empty root. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-TAG-007 (A descriptor's descCRC equals the CRC-ITU-T (polynomial x16+x12+x5+1) of the descCRCLength bytes after its 16-byte tag; a zero descCRCLength gives a zero CRC. The writer-made exception is the open logical volume integrity descriptor that linux v2.6.30 to v5.0 leaves with a stale CRC on an unclean stop (UDF-LVID-095).): fileSetNum of the fileSetDesc of the file set descriptor = fileSetNum ^ 0x00000001. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it uses a file set descriptor whose checksum over the content is wrong.
