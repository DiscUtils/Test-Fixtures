# squashfs-time-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-TIME-010: Superblock mkfs_time differs from the inode mtimes (independent fields).
A reader with the mistake gives each object the volume's time.
On this image `time-of-volume` (other data) of `wrongreaders.py` differs from Linux.
