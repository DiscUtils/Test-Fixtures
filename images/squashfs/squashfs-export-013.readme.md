# squashfs-export-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block.

SQUASHFS-EXPORT-013: EXPORT flag set in the superblock but lookup_table_start=-1: how the reader and writers treat it.
A reader with the mistake goes by the flag: looks for a table that is not there and refuses the volume.
On this image `export-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
