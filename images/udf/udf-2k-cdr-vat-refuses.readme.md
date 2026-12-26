# udf-2k-cdr-vat-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the virtual one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VAT-295: udf:vat.entries_past_partition & udf:vat.form=2.00.

The allocation table as mkudffs once wrote it on a big-endian machine, with its numbers the wrong way round. No reader is expected to open it; it should fail without a crash or an endless search.
