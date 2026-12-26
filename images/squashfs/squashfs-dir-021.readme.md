# squashfs-dir-021

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-021: Entry type 0 (unknown) in an entry: readdir yields DT_UNKNOWN (reader-only).
A reader with the mistake takes type 0 for damage: the listing breaks off there.
On this image `type-zero-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
