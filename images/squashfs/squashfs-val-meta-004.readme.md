# squashfs-val-meta-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-META-004: metadata reference with in-block offset 0 and offset 8191 (largest below 8192).
A reader with the mistake keeps 12 bits of an offset: other inodes.
On this image `inode-offset-12` (other data) and `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
