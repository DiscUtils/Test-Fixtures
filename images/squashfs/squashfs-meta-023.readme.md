# squashfs-meta-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 5 inodes.

SQUASHFS-META-023: Table absent from the image: its superblock pointer is 0xFFFFFFFFFFFFFFFF and no metadata blocks are written for it (xattr id table, lookup/export table, fragment table).
A reader with the mistake takes the sentinel for a place: refuses the volume.
On this image `xattr-table-always` (refuses what Linux reads) and `export-wanted` (refuses what Linux reads) and `fragment-table-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
