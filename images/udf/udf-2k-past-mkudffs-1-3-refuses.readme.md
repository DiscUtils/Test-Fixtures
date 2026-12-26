# udf-2k-past-mkudffs-1-3-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-ANCHOR-245: udf:vrs.sequence=none & udf:anchor.at512 & !udf:anchor.at256. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

mkudffs 1.3 made this volume with its option for a bridge to ISO 9660, but left out all recognition descriptors. The driver refuses it.
