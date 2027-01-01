# squashfs-val-meta-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lz4, 131072-byte blocks, 2 inodes, 1 fragment block.

SQUASHFS-VAL-META-007: Metadata block stored as compressed (header bit 15 clear) with a stored length larger than its uncompressed content (tools-ng lz4).
A reader with the mistake refuses a compressed block that is no smaller than what it holds: what lies in it fails.
On this image `expanded-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
