# squashfs-inv-directory-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-010 (A directory entry's inode_number is the header's inode_number plus a signed 16-bit difference, and the sum is the inode number stored in the referenced inode; the header's inode_number is an inode number present in the filesystem.): set dirent:/b inode_number=0x4000.
A reader with the mistake gives b an inode number that no inode has.
On this image `number-from-entry` (other data) of `wrongreaders.py` differs from Linux.
