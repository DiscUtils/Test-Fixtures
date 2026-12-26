# squashfs-sb-033

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 4 inodes.

SQUASHFS-SB-033: fragment_table_start = 0xffffffffffffffff when fragments=0 (no fragment table).
A reader with the mistake takes the sentinel for a place: refuses the volume.
On this image `fragment-table-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
