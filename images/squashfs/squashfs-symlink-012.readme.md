# squashfs-symlink-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 257 inodes, an export table.

SQUASHFS-SYMLINK-012: symlink target spanning two metadata blocks (long target begun late in a block).
A reader with the mistake reads a target from one metadata block only: the link fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
