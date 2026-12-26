# squashfs-inv-xattr-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-012 (vsize of a value fits a signed 32-bit int (below 2^31)): set xval:/f:0 vsize=0x80000010. the low half is 16, not 0.
A reader with the mistake keeps 16 bits of the size: the value of f goes on into the next record.
On this image `value-size-16` (other data) of `wrongreaders.py` differs from Linux.
