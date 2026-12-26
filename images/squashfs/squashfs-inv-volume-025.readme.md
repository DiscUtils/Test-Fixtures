# squashfs-inv-volume-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-VOLUME-025 (export table entry n (1 to inodes) is the inode reference (metadata block start << 16 | offset) of the inode with inode number n; every number 1..inodes has an entry): set export:1 ref=ref:inode:/.
A reader with the mistake gives an error for the handle whose entry names another inode, where Linux opens that one.
On this image `export-asked` (silent zeros) of `wrongreaders.py` differs from Linux.
