# udf-val-vrs-009

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A partition table in the first sector that covers the volume itself, which mkudffs writes so that Windows shows the disk. It exists because the disk and its only partition begin at the same sector.
