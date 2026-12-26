# squashfs-dir-028

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 14 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-028: Nested directories at depth 1, 2 and deep: each with its own listing and parent_inode chain.
A reader with the mistake reads from the start of the metadata block: another folder's entries at each depth.
On this image `dir-offset-ignored` (other data) of `wrongreaders.py` differs from Linux.
