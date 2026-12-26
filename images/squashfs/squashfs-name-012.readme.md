# squashfs-name-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 33 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-012: Name bytes plus 8-byte entry headers that fill exactly one 8192-byte metadata block.
Stays in the metadata block that is read to its end: the next entry is not found; no reader is named: a reader that does not go to the next block fails on every larger volume.
