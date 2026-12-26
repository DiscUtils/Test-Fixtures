# squashfs-inv-inode-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table, 1 attribute list.

Break of SQUASHFS-INV-INODE-009 (Exactly symlink_size target bytes follow a symlink inode's fixed part (not NUL-terminated, may cross a metadata block), and the extended symlink adds a 4-byte xattr index directly after them): set inode:/l symlink_size=3.
A reader with the mistake gives the target abc, and no attributes.
On this image `xattr-missing-is-none` (other data) of `wrongreaders.py` differs from Linux.
