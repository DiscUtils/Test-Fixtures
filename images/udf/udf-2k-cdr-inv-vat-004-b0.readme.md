# udf-2k-cdr-inv-vat-004-b0

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-004: descTag.tagIdent of the extendedFileEntry of the VAT file entry = le16 0. The mistake it shows: mounts without a virtual allocation table.

Break of UDF-INV-VAT-004 (The last recorded block of a volume with a virtual partition map, or one of the three blocks before it, or the last block of the device or one of the three blocks before that, holds a file entry that is the VAT file (no block before the partition start counts)): descTag.tagIdent of the extendedFileEntry of the VAT file entry = le16 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it mounts without a virtual allocation table.
