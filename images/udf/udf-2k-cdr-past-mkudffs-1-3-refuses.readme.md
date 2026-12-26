# udf-2k-cdr-past-mkudffs-1-3-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, virtual (the file set on the type1 one); no free space map in the partition header.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VAT-245: udf:map.virtual & udf:fsd.partition=0. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

mkudffs 1.3 put the allocation table of a write-once disc in a block outside its partition. The driver of today refuses the volume, and it shows how a reader fails when the table cannot be found.
