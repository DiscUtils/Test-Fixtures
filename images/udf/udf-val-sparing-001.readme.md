# udf-val-sparing-001

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps sparable; a free space bitmap.

A rewritable disc: the partition is sparable, with its sparing tables still empty, and the volume carries the system stream for the blocks set aside. A reader has to accept the map even when nothing is remapped.
