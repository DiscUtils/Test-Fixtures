# squashfs-val-dir-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-004: Directory header count field 255 (256 entries, SQUASHFS_DIR_COUNT, the stated run maximum) for a directory of 256 entries.
A reader with the mistake takes the count field for the number of entries: 255 names, and garbage behind them.
On this image `count-as-is` (other data) of `wrongreaders.py` differs from Linux.
