# udf-2k-cdr-inv-vat-020

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-020: descTag.tagLocation of the extendedFileEntry of the VAT file entry = le32: previous tagLocation + 1. The mistake it shows: finds no table whose tag fits, reads the partition below in its place and shows an older folder. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VAT-020 (The tagLocation of the VAT file entry's descriptor tag equals the block (relative to the start of the partition) it is stored in; the writer-made exception is mkudffs 1.0.0b1 to 1.3, which gives the CD-R VAT file entry in the last block tag location 0 (UDF-VAT-245)): descTag.tagLocation of the extendedFileEntry of the VAT file entry = le32: previous tagLocation + 1. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it finds no table whose tag fits, reads the partition below in its place and shows an older folder.
