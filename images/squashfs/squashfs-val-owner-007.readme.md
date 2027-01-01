# squashfs-val-owner-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-007: owner fields in every inode kind (directory, file, symlink, block device, character device, fifo, socket each carry uid and guid index at bytes 4 and 6).
A reader with the mistake reads the owner of files and folders only, or at another place for the other inode types, and shows 0 or a wrong owner for symlinks, devices, pipes and sockets.
On this image `owner-files-folders` (other data) of `wrongreaders.py` differs from Linux.
