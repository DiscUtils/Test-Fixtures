# squashfs-val-special-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SPECIAL-004: Device inode nlink greater than 1 (nlink 2; nlink 1 is the normal form of SQUASHFS-DEV-001) [2].
A reader with the mistake gives a device one link, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
