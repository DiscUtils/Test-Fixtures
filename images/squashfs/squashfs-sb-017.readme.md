# squashfs-sb-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-017: flags bit 2 (SQUASHFS_CHECK, mask 0x0004) set: the checkdata bit of format 3.x, unused in 4.0 (past form: squashfs-tools 3.x); the kernel ignores it.
A reader with the mistake takes a flag that is not used for damage: refuses the volume.
On this image `flags-known` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
