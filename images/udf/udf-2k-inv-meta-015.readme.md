# udf-2k-inv-meta-015

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 2048-byte blocks; partition maps type1, metadata; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-META-015: extPosition of the metadata file (EFE): the first short_ad of its allocation descriptors = le32 extPosition + 1. The mistake it shows: drops the metadata file, takes its blocks for those of the partition below and shows another volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-META-015 (Extents of the metadata and mirror files of type recorded-and-allocated start at a logical block that is a multiple of the map's alignUnitSize and have lengths that are multiples of allocUnitSize times the block size): extPosition of the metadata file (EFE): the first short_ad of its allocation descriptors = le32 extPosition + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it drops the metadata file, takes its blocks for those of the partition below and shows another volume.
