# squashfs-val-symlink-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes.

SQUASHFS-VAL-SYMLINK-002: Symlink with empty target (symlink_size 0).
A reader with the mistake takes an empty target for damage: the link fails.
On this image `empty-link-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
