# squashfs-inode-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-INODE-010: inode numbers consecutive 1..N in mksquashfs write order (root gets the last number).
Gives all entries the header's inode number; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
