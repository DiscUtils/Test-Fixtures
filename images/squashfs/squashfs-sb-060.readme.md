# squashfs-sb-060

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, superblock at byte 4096, 1 fragment block, an export table.

SQUASHFS-SB-060: Filesystem at a non-zero offset in its file: superblock at byte 4096, all stored positions relative to the superblock.
A reader with the mistake looks for the superblock at byte 0 of the disk: refuses the volume.
On this image `starts-at-zero` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
