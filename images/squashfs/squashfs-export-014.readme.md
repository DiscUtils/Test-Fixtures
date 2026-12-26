# squashfs-export-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-014: EXPORT flag clear but an export table is present (lookup_table_start != -1).
A reader with the mistake goes by the flag: gives no handles though the table is there.
On this image `export-by-flag` (silent zeros) of `wrongreaders.py` differs from Linux.
