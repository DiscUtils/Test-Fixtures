# udf-chk-vat-023

**Facts** (generated from the build log and the tally): a 600 KiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-CHK-VAT-023: vatIdent.ident (first character) of the virtualAllocationTable15 of the VAT file entry = 0x00. The mistake it shows: opens the volume but shows an empty or partial tree, or wrong bytes for /file, instead of refusing it or reading it in full. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

UDF-CHK-VAT-023 (vatIdent.ident (first character) of the virtualAllocationTable15 of the VAT file entry = 0x00.): vatIdent.ident (first character) of the virtualAllocationTable15 of the VAT file entry = 0x00. The volume is the plain one of its medium and revision with this one thing wrong; checksums are right unless they are the subject. Readers differ here, and the manifest's `expect` holds the one right answer. One kind of reader refuses the table as its trailer has another name.
