# squashfs-owner-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-004: id table entry above 65535 (uid 70000 reachable only through the 32-bit id table; the inode holds index 0).
A reader with the mistake keeps 16 bits of an id: 4464 for 70000.
On this image `ids-16` (other data) of `wrongreaders.py` differs from Linux.
