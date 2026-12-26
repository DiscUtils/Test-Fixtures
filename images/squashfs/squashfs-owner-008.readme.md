# squashfs-owner-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-008: owner fields in every inode kind (directory, file, symlink, block device, character device, fifo, socket each carry uid and guid index at bytes 4 and 6).
A reader with the mistake takes the index for the id: small numbers for all owners.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
