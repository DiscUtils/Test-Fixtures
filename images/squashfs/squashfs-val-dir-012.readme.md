# squashfs-val-dir-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, an export table.

SQUASHFS-VAL-DIR-012: Directory header count 0xFFFFFFFF: count + 1 wraps to 0 and the header is read as an empty run (reader-only).
A reader with the mistake takes the count 0xFFFFFFFF for damage: the folder's file is missing.
On this image `wrap-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
