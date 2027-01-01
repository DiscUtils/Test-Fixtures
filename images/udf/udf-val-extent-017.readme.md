# udf-val-extent-017

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Linux 2.6.12 made an empty file longer, and its list of extents does not cover the size. Linux gives zeros for the whole length. A reader that goes by the extents shows a shorter file.
