# squashfs-inv-xattr-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-009 (The count of an xattr id entry agrees with the key/value entries stored in its set: the entries it reads lie inside the xattr table. Exception: SQUASHFS-XATTR-095, where the 16-bit name size has wrapped, so the entry as read runs past the table): set xid:0 count=1000.
A reader with the mistake takes what it can read: f has the attribute of g too.
On this image `attributes-until-error` (other data) of `wrongreaders.py` differs from Linux.
