# udf-2k-pmap-unobserved-8

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1, unknown, type1 (the file set on the type1 one); a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-PMAP-037: udf:map.order=type1,unknown,type1 & udf:fsd.root_partition=1. The mistake it shows: leaves the unknown map out of the count: number 1 becomes the next map, and the root opens where the driver refuses it.

The root directory is in a partition whose map is of a kind that nobody knows. The driver refuses the volume, and a reader that drops the map opens the wrong partition.
