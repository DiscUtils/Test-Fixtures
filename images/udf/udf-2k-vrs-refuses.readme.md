# udf-2k-vrs-refuses

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VRS-011: udf:vrs.gap_before_nsr. The mistake it shows: opens the volume but lists wrong, missing or damaged objects. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

There is an empty slot between the first recognition descriptor and the one that names the standard. The driver stops there and refuses the volume; a reader that goes on opens it.
