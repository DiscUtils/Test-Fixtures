# squashfs-inv-xattr-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-015 (the reference squashfs_xattr_id.xattr of an id entry points at the first entry of its set inside the xattr table; the rule covers the low 48 bits of the reference, bits 48-63 are ignored): set xid:0 xattr=5. the reference names the value's record in the entry.
A reader with the mistake takes the value's size for a type: f has an attribute security. that is all of the table behind it.
On this image `short-reads-fine` (other data) of `wrongreaders.py` differs from Linux.
