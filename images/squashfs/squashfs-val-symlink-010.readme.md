# squashfs-val-symlink-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-VAL-SYMLINK-010: symlink target with a NUL inside the stored byte count (reader-only).
A reader with the mistake gives the bytes behind the 0 byte too, which the driver does not.
On this image `link-whole` (other data) of `wrongreaders.py` differs from Linux.
