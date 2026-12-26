# squashfs-dir-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-013: Header inode_number is the first entry's inode number; entry inode_number holds signed 16-bit differences: 0, positive and negative.
Reads the difference as unsigned: inode numbers 65536 too high; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
