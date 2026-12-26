# squashfs-diridx-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 408 inodes, an export table.

SQUASHFS-DIRIDX-007: Extended directory inode whose index straddles an inode metadata block boundary: inode size 40 + sum(12 + name_len) with the next inode following the index.
A reader with the mistake reads an inode from one metadata block only: the index is not read to its end.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
