# udf-2k-cdr-inv-vat-016

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-INV-VAT-016: lengthHeader of the virtualAllocationTable20 of the VAT file entry = le16 148. The mistake it shows: drops a table with a short header, reads the partition below in its place and shows an older folder. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of UDF-INV-VAT-016 (The lengthHeader of a VAT 2.00 header is at least 152, the size of the fixed header): lengthHeader of the virtualAllocationTable20 of the VAT file entry = le16 148. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. A reader that does not check it drops a table with a short header, reads the partition below in its place and shows an older folder.
