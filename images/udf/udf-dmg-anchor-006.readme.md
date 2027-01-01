# udf-dmg-anchor-006

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

Anchors at the end of the volume name another volume descriptor sequence (copies at blocks 32 to 37, volume name ALTVDS) than the anchor at block 256, which is tried first. It is the own image of UDF-DMG-ANCHOR-006, which a shared image also holds among other breaks.
