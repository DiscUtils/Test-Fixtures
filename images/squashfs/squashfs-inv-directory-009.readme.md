# squashfs-inv-directory-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 301 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-009 (A directory header's start_block and an entry's offset reference an inode: start_block is the offset of a metadata block inside the inode table and offset (0 to 8191) lies inside it, at the start of an inode.): set dirent:/n000 offset=8192.
A reader with the mistake takes the table for one run of bytes: n000 is the inode at the start of the next metadata block, another file.
On this image `offset-carries-on` (other data) of `wrongreaders.py` differs from Linux.
