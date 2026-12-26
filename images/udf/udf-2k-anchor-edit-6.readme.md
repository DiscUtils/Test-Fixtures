# udf-2k-anchor-edit-6

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-ANCHOR-028: udf:vol.anchor_searched & udf:anchor.used=other. The mistake it shows: finds no volume unless it is told the block. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The only anchor is at a block where nobody looks. The volume opens only when the user names the block, as with the driver's `anchor=` option.
