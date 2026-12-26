# udf-2k-cdr-r150-inv-vat-019

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-019: long_ad[0].extLocation.partitionReferenceNum of the allocation descriptors of the VAT file entry = le16 1. The mistake it shows: cannot read the table, takes the partition below in its place and shows an older folder. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VAT-019 (Every allocation descriptor of a VAT file held in extents names the partition of the VAT file entry's own ICB (the type 1 partition), not another partition map): long_ad[0].extLocation.partitionReferenceNum of the allocation descriptors of the VAT file entry = le16 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it cannot read the table, takes the partition below in its place and shows an older folder.
