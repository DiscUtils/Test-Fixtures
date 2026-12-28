# squashfs-name-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block.

SQUASHFS-NAME-010: Duplicate names of at most 255 bytes in one directory: lookup returns the first match.
A reader with the mistake gives the last of two entries of one name, where the driver gives the first.
On this image `last-match` (other data) of `wrongreaders.py` differs from Linux.
