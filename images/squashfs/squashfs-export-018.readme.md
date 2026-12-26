# squashfs-export-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-018: Export-enabled image whose file inode stores an inode_number larger than superblock.inodes: the export lookup of that number is outside the table (table has inodes entries) while a path lookup still works.
A reader with the mistake holds the inode's number against the count: the file fails.
On this image `number-bound` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
