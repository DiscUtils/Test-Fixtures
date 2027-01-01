# udf-dmg-anchor-002

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Only the anchor 256 blocks before the end is left. A reader that looks at block 256 or at the last block alone does not find the volume.
