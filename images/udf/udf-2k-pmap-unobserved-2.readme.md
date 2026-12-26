# udf-2k-pmap-unobserved-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The partition map says that its partition is on another disc of a set. There is only this disk, and the driver opens it anyway.
