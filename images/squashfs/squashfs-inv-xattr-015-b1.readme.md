# squashfs-inv-xattr-015-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-015 (the reference squashfs_xattr_id.xattr of an id entry points at the first entry of its set inside the xattr table; the rule covers the low 48 bits of the reference, bits 48-63 are ignored): set xid:0 xattr=4294967310. the low half names the list of g.
A reader with the mistake keeps 32 bits of the reference: f has the attribute of g.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
