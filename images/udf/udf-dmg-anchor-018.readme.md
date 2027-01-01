# udf-dmg-anchor-018

**Facts** (generated from the build log and the tally): a 8196 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

For UDF-DMG-ANCHOR-018: the anchor at block 256 is lost and the disk is two blocks longer than the volume, so the end anchors stand at the disk's last block minus 2 and minus 258. Linux 7.3 finds the anchor in its run of last-block candidates (super.c:1967-2003) and reads the whole tree; udfinfo 2.3 and 7-Zip 23.01, which look only at 256, the last block and 256 before it, find no volume. Both answers are right.
