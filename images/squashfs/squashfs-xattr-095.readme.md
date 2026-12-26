# squashfs-xattr-095

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-095: xattr name longer than 65535 bytes after its prefix: the le16 size field holds the length mod 65536 while every name byte is stored.
Takes the name that is there and gives it out as an attribute, where the list must fail; no reader is named: the list fails in Linux; what a reader gives before it fails is its own choice.
