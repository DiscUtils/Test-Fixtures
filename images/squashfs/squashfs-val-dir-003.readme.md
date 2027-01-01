# squashfs-val-dir-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 251 inodes, 1 fragment block.

SQUASHFS-VAL-DIR-003: Basic directory inode with the 16-bit file_size maximum region: listing of about 65532 bytes (largest a basic inode holds; ref:inode/basic versus extended directory choice).
A reader with the mistake takes the size of the listing for a signed number of 16 bits: the folder is empty.
On this image `folder-size-signed` (other data) of `wrongreaders.py` differs from Linux.
