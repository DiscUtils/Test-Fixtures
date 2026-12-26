# squashfs-sb-041

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-041: Flags bit 8 and 9 (xattr bits) set or clear against the xattr_id_table_start sentinel (meaning belongs to xattr; kernel ignores these bits).
A reader with the mistake goes by the flags: the attributes are missing; where bit 8 is set alone and there is no table, nobody goes wrong.
