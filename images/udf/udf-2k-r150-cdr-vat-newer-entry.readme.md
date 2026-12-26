# udf-2k-r150-cdr-vat-newer-entry

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 1.50 (minimum read 1.50, minimum write 1.50, maximum write 1.50) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VAT-302: udf:vat.other_entry_last. The mistake it shows: takes the file entry in the last block for the table: no file opens. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The last recorded block holds a newer entry of a file that no allocation table names yet; the table's own entry is one block before it. A reader should go back to the table and show the file as the table has it.
