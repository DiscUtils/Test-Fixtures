# udf-val-anchor-003

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

The only anchor is at sector 512, the place the standard keeps for discs that were not closed. A reader that tries the three usual places and stops cannot open this volume. Linux and Windows open it. A reader may refuse it, because the standard allows this anchor only on an unclosed CD-R.
