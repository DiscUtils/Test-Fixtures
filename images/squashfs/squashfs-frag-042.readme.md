# squashfs-frag-042

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-042: Superblock flag ALWAYS_FRAG (bit 5) set while a file's tail is stored as a short data block with fragment 0xFFFFFFFF.
A reader with the mistake expects each tail in a fragment, as the flag says: the end of the file is missing.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
