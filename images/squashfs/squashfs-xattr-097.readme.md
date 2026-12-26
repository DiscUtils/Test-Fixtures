# squashfs-xattr-097

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-097: out-of-line xattr value reference that points at its own {vsize 8, reference} record: one reference is followed and the 8 reference bytes are the value.
Follows the reference a second time: goes round, or gives other bytes; no reader is named: a reader that follows a reference twice fails on every value out of line.
