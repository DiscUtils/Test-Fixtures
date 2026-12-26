# squashfs-sb-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-018: flags bits 12-15 (0xF000, undefined) set: the kernel ignores unknown flag bits.
A reader with the mistake takes a flag that is not defined for damage: refuses the volume.
On this image `flags-known` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
