# udf-2k-cdr-inv-vat-022

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-022: extent position (short_ad and long_ad: logical block number) of the allocation descriptors of the VAT file entry (the n-th descriptor, n = 0) = device block count (one past the last block), le32. The mistake it shows: mounts without the table and takes the blocks of the partition below for the virtual ones.

Break of UDF-INV-VAT-022 (The allocation descriptors of a VAT file entry whose data is not in the ICB name extents that lie inside the volume and are readable): extent position (short_ad and long_ad: logical block number) of the allocation descriptors of the VAT file entry (the n-th descriptor, n = 0) = device block count (one past the last block), le32. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it mounts without the table and takes the blocks of the partition below for the virtual ones.
