# squashfs-inv-xattr-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

Break of SQUASHFS-INV-XATTR-014 (an out-of-line value reference (block start, offset) lands on a value record inside a valid xattr metadata block; the rule covers the low 48 bits of the reference, bits 48-63 are ignored): set xval:/f:0 ref=9012.
A reader with the mistake takes the table for one run of bytes: user.a has the value of user.d.
On this image `offset-carries-on` (other data) of `wrongreaders.py` differs from Linux.
