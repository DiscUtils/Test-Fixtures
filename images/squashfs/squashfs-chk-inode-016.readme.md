# squashfs-chk-inode-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 95 inodes, 3 fragment blocks, an export table.

Break of SQUASHFS-CHK-INODE-016 (The inode_type of every inode is one of 1..14 (basic and extended types)): set inode:/d inode_type=15. the inode is that of a folder, whose fields name a fragment when read as a file's.
A reader with the mistake takes the folder d for a file, with a part of another file's data.
On this image `unknown-is-file` (other data) of `wrongreaders.py` differs from Linux.
