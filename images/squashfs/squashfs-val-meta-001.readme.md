# squashfs-val-meta-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-META-001: metadata block header bit 15 set (0x8000|n), n<8192: stored uncompressed because compression did not shrink it.
A reader with the mistake takes every metadata block for compressed: refuses the volume, or the objects in the raw block fail.
On this image `meta-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
