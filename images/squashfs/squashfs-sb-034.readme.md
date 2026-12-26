# squashfs-sb-034

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-034: xattr_id_table_start = -1 (no xattrs).
A reader with the mistake takes the sentinel for a place: refuses the volume.
On this image `xattr-table-always` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
