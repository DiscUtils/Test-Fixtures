# squashfs-frag-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-018: Extended file inode with a valid fragment index and xattr index SQUASHFS_INVALID_XATTR (0xFFFFFFFF): two separate sentinel fields that share one value.
A reader with the mistake takes 0xFFFFFFFF for an attribute index: the file fails.
On this image `xattr-none-is-index` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
