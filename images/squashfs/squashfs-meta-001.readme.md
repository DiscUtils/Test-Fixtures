# squashfs-meta-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-META-001: metadata block header bit 15 clear, size < 8192: compressed metadata block (typical).
A reader with the mistake takes every metadata block for raw: refuses the volume.
On this image `meta-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
