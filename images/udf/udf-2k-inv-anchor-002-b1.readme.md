# udf-2k-inv-anchor-002-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-ANCHOR-002 (Every anchor's tagLocation equals the number of the sector it lies in, its tagChecksum equals the byte sum of tag bytes 0-3 and 5-15 modulo 256, and its descCRC equals the CRC-ITU-T of the descCRCLength bytes after the tag): mainVolDescSeqExt.extLocation of the anchorVolDescPtr at the sector 256 of the volume = le32: 112 (another volume descriptor sequence, of the volume `Other`). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it follows the anchor at 256 although its CRC does not fit, and shows the volume `Other` with the file `other`.
