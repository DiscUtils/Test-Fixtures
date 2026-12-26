# squashfs-sb-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes.

SQUASHFS-SB-014: flags bit 9 (NO_XATTR, mask 0x0200) set: no xattrs in the image, xattr_id_table_start = 0xFFFFFFFFFFFFFFFF.
A reader with the mistake takes the sentinel for a place: refuses the volume.
On this image `xattr-table-always` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
