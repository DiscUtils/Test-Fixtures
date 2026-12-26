# udf-2k-two-sessions

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks, beginning at block 2048; partition maps type1; a free space bitmap.

A disk with two sessions, each a whole volume with its own name and file. A reader has to be told of the second one, or find it from the end; one that starts at the front shows the first.
