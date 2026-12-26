# squashfs-export-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-017: Export entry at index n-1 points to an inode whose stored inode_number is not n (reader-only): the export lookup by number and the number stored in the inode disagree.
A reader with the mistake takes the number of the handle for the inode's: does not see that the entry leads to another inode.
On this image `export-asked` (silent zeros) of `wrongreaders.py` differs from Linux.
