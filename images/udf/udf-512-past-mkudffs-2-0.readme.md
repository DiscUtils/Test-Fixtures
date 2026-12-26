# udf-512-past-mkudffs-2-0

**Facts** (generated from the build log and the tally): a 100 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 512-byte blocks; partition maps type1; a free space bitmap.

A tiny volume from mkudffs 2.0, with shorter descriptor sequences than usual. A reader has to take the place and length of both from the anchor.
