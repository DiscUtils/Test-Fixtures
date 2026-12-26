# squashfs-meta-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 257 inodes, 1 fragment block, an export table.

SQUASHFS-META-014: metadata entry ending exactly at the 8192 boundary, next entry starts at offset 0 of the next block.
Stays in the metadata block that is read to its end: the next structure is not found; no reader is named: a reader that does not go to the next block fails on every larger volume.
