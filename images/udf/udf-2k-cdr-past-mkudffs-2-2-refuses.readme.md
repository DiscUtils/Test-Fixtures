# udf-2k-cdr-past-mkudffs-2-2-refuses

**Facts** (generated from the build log and the tally): a 7680 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual; no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-ANCHOR-320: udf:map.virtual & udf:anchor.at256 & udf:anchor.at_last & !udf:vat.form. The mistake it shows: looks for the table in the last block, where the second anchor is. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

mkudffs 2.2 put a second anchor behind the allocation table of a write-once disc. The table is therefore not in the last block, where the driver looks for it, and it refuses the volume.
