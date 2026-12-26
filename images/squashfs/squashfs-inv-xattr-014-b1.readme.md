# squashfs-inv-xattr-014-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-014 (an out-of-line value reference (block start, offset) lands on a value record inside a valid xattr metadata block; the rule covers the low 48 bits of the reference, bits 48-63 are ignored): set xval:/f:0 ref=4294967617. the low half names another value.
A reader with the mistake keeps 32 bits of the reference: a file has the value of another.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
