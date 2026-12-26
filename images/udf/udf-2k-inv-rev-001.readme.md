# udf-2k-inv-rev-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.61, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Break of UDF-INV-REV-001 (The minUDFReadRev field of the LVID's implementation use is at most 0x0260, the highest UDF revision a reader of this catalog reads): minUDFReadRev of the logicalVolIntegrityDescImpUse of the logical volume integrity descriptor = 0x0261 (le16). The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader mounts a volume that says a newer reader is needed.
