# udf-2k-cdr-objects-edit-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VAT-011: udf:vat.blocks_before_last>=1 & udf:vat.blocks_before_last<=3. The mistake it shows: opens the volume without the table: takes virtual block numbers for physical ones, so the root or /file is wrong or missing and no error is given. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A write-once disc whose last block is not the table's entry, as damaged or oddly closed discs have it. A reader has to look a few blocks back.
