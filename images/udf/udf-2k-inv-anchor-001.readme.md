# udf-2k-inv-anchor-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-ANCHOR-001 (The anchor volume descriptor pointers at last block minus 256 and at the last block name the same main volume descriptor sequence extent location as the anchor at sector 256): mainVolDescSeqExt.extLocation of the anchorVolDescPtr at the sector 3839 of the volume = le32: extLocation of the anchor at sector 256, plus 16. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader starts with the anchor before the last block and shows the volume `Other` with the file `other`.
