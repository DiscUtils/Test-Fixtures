# squashfs-symlink-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes.

SQUASHFS-SYMLINK-015: symlink target of 101 bytes or more from tar (GNU long link or pax linkpath), not the 100-byte header field [GNU long link entry].
A reader with the mistake leaves out the target's last byte.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
