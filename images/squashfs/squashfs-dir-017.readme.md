# squashfs-dir-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 122 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-017: Writer starts a new header when the entries since the last index point would exceed 8192 bytes (mksquashfs) or the block would overflow (libsquashfs).
A reader with the mistake reads the first header's entries only: names are missing.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
