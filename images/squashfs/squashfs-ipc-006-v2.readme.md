# squashfs-ipc-006-v2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-IPC-006: Fifo or socket inode keeps only permission bits in the mode field; the driver ORs the type and sets rdev 0 [0666].
Takes the kind of node from the mode, which holds permissions only: the node fails; no reader is named: every volume has it, so a reader that is wrong here reads none.
