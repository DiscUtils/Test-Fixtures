# squashfs-symlink-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SYMLINK-013: symlink_size field differing from the stored target bytes (size edit).
A reader with the mistake leaves out the last byte of what symlink_size says.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
