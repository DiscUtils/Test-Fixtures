# squashfs-name-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes.

SQUASHFS-NAME-016: Entry name longer than 256 bytes stored whole (300 bytes, size field 299).
A reader with the mistake lets a name have any length: shows one that no path can hold.
On this image `any-name-length` (other data) of `wrongreaders.py` differs from Linux.
