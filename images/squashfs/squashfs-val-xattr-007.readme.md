# squashfs-val-xattr-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 513 inodes, 1 fragment block, an export table, 512 attribute lists.

SQUASHFS-VAL-XATTR-007: xattr id table with xattr_ids = 512 (a metadata block holds 8192/16 = 512 ids): exactly one full block.
A reader with the mistake takes the last index for one too many: the last file fails.
On this image `xattr-last-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
