# squashfs-val-meta-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 129 inodes, an export table.

SQUASHFS-VAL-META-003: uncompressed metadata block of 1 byte (header 0x8001), the minimum size.
A reader with the mistake takes a block of one byte for damage: what lies in it fails.
On this image `meta-above-one` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
