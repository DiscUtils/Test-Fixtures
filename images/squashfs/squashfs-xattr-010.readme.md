# squashfs-xattr-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-010: xattr name longer than 255 bytes up to 65535 (le16 size field maximum).
No reader is named, and one that refuses it or leaves it out does what Linux does.
