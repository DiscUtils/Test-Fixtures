# squashfs-frag-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-FRAG-014: Inode fragment index SQUASHFS_INVALID_FRAG (0xFFFFFFFF): the file has no tail end (size is a multiple of the block size, or tail end disabled).
A reader with the mistake expects a word for a tail that is not there: the inode behind this one is read from the wrong place.
On this image `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
