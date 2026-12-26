# squashfs-meta-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-META-016: all metadata uncompressed (-noI plus uncompressed id/fragment/export tables): every metadata header has bit 15 set.
A reader with the mistake takes every metadata block for compressed: refuses the volume.
On this image `meta-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
