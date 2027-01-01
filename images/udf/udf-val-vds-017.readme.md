# udf-val-vds-017

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The descriptors of the volume are spread over a chain of 64 pointers, the most that the driver follows. The partition's descriptor is at the end of the chain. The reserve sequence points into the same chain, so there is no other way to the partition.
