# squashfs-val-shared-3

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 139 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-009: Entry whose 8-byte header sits in the last 1..7 bytes of a metadata block and its name in the next block, versus an entry ending exactly at the block end [fixed part ends exactly at the boundary, name in the next block].
A reader with the mistake reads an entry from one metadata block only, or stays in a block that is used up: the listing breaks off at the block's end.
On this image `entry-in-one-block` (refuses what Linux reads) and `stays-at-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
