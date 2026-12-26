# udf-2k-cdr-inv-vat-014-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-014: icbTag.fileType of the extendedFileEntry of the VAT file entry = 0x64. The mistake it shows: finds no table, reads the partition below in its place and shows an older folder. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VAT-014 (The ICB tag file type of the VAT file entry is 248 for the 2.00 form and 0 for the 1.50 form): icbTag.fileType of the extendedFileEntry of the VAT file entry = 0x64. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it finds no table, reads the partition below in its place and shows an older folder.
