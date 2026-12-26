# squashfs-xattr-088

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 521 inodes, 1 fragment block, an export table, 520 attribute lists.

SQUASHFS-XATTR-088: Xattr id table with at least 513 ids (two id metadata blocks) whose entries from the second block point into the second and later metadata blocks of the xattr key/value table; an inode with an id from the second id block lists its xattrs from a nonzero kv block start plus offset.
A reader with the mistake looks for every list in the first metadata block: another file's attributes.
On this image `xattr-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
