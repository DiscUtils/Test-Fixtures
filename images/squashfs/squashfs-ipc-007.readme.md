# squashfs-ipc-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-IPC-007: Fifo or socket inode with stored nlink 0.
A reader with the mistake gives a node one link where 0 is stored.
On this image `nlink-at-least-one` (other data) of `wrongreaders.py` differs from Linux.
