# squashfs-inv-inode-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-INODE-002 (The mode word of every inode carries permission bits only: no S_IFMT file-type bits (the type comes from inode_type), except the past form of squashfs-tools-ng before 0.7.0, which also stores the file type bits (SQUASHFS-INODE-040)): set inode:/f mode=|0x1000. the type bits are those of a fifo.
A reader with the mistake takes f for a pipe.
On this image `type-from-mode` (other data) of `wrongreaders.py` differs from Linux.
