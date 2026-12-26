# squashfs-inv-directory-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-011 (A directory entry's type matches the type of the inode it references (the basic code of that inode's type).): set dirent:/b type=6. the type is that of a fifo.
A reader with the mistake gives b as a pipe, and no data.
On this image `entry-type-trusted` (other data) of `wrongreaders.py` differs from Linux.
