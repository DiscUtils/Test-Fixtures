# squashfs-dir-045

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-045: Directory header inode_number plus entry inode_number delta overflows 32 bits or yields 0 (reader-only field-edit).
A reader with the mistake takes the inode's number from its entry, which is 0 or gone past 32 bits.
On this image `number-from-entry` (other data) of `wrongreaders.py` differs from Linux.
