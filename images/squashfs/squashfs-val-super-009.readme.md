# squashfs-val-super-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SUPER-009: Superblock root_inode (offset 32, 8 bytes) with bits 48-63 set (value | 0x0001000000000000) on a fresh SQUASHFS-SB-036 base: the kernel drops them via SQUASHFS_INODE_BLK, so the mount succeeds and reads as the unedited base.
A reader with the mistake counts all bits of the root's reference: refuses the volume.
On this image `root-high-bits` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
