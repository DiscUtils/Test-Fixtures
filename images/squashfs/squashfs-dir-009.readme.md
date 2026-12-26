# squashfs-dir-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 302 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-009: Extended directory inode with 32-bit file_size above 65535 (listing larger than a basic inode describes).
A reader with the mistake reads the first header's entries only: names are missing.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
