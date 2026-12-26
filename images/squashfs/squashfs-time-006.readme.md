# squashfs-time-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 7 inodes, 1 fragment block, an export table.

SQUASHFS-TIME-006: Inode mtime stored in each inode kind separately (file, directory, symlink, device, fifo, socket).
A reader with the mistake gives each object the volume's time.
On this image `time-of-volume` (other data) of `wrongreaders.py` differs from Linux.
