# squashfs-dir-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 251 inodes, 1 fragment block.

SQUASHFS-DIR-005: Basic directory inode with the 16-bit file_size maximum region: listing of about 65532 bytes (largest a basic inode holds; ref:inode/basic versus extended directory choice).
A reader with the mistake reads the first header's entries only: 256 names of the folder's thousands.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
