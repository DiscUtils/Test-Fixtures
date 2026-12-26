# udf-2k-cdr-ro-vat-unobserved-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VAT-035: udf:vat.data_at_header=002a4d69. The mistake it shows: takes the identifier bytes at the start of the VAT entries for an implementation use area, although the header gives its length as 0, skips 32 bytes and opens the volume.

The allocation table says that it has no use area, although bytes that look like one follow its header. They count as entries, so every address is wrong and the driver refuses the volume.
