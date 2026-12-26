# squashfs-sb-031

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, an export table.

SQUASHFS-SB-031: inode_table_start = 96 (right after the superblock, no compressor options block).
Reads options at byte 96 all the same: takes the inode table for them and refuses; no reader is named: every volume has it, so a reader that is wrong here reads none.
