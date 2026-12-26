# squashfs-export-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-016: Hard-linked file in an image with an export table: two directory entries and one inode share one inode number; superblock inodes and the export entry count count inodes, not names, and the table has a single entry for the shared number.
A file with two names and one entry in the table; no reader is named: the entry leads to the inode, whichever name one came by.
