# squashfs-xattr-038

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-XATTR-038: superblock xattr_id_table_start = invalid sentinel but NO_XATTRS flag clear (image has no xattrs, flag not set).
Takes the clear flag for a table; no reader is named: mksquashfs leaves it clear on every volume without attributes, so nobody can.
