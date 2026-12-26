# udf-2k-cdr-inv-vat-029-b1

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-029: fileType in the ICB tag of the extendedFileEntry of the VAT file entry = 0. The mistake it shows: takes the table for one of the older form, as its file type says so, reads the header as entries, and shows wrong or missing objects instead of refusing the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VAT-029 (The VAT file entry of a volume with a virtual map lies in the newest recorded block, and its file type is 248 under a 2.00 map or 0 under a 1.50 map): fileType in the ICB tag of the extendedFileEntry of the VAT file entry = 0. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader takes the table for one of the older form, as its file type says so.
