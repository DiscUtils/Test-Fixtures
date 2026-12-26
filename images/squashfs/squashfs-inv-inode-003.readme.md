# squashfs-inv-inode-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

Break of SQUASHFS-INV-INODE-003 (The uid index of every inode is below the superblock no_ids (it indexes the id table)): set inode:/f uid=5. the index is a few above the count, not 65535.
A reader with the mistake reads on behind the id table: the owner of f is a number made of an attribute's name.
On this image `carries-on-anywhere` (other data) of `wrongreaders.py` differs from Linux.
