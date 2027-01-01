# squashfs-val-file-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 256 inodes, 2 fragment blocks, an export table.

SQUASHFS-VAL-FILE-011: Regular file whose block list straddles a metadata block boundary in the inode table (inode starts near the end of one metadata block, list continues in the next).
A reader with the mistake reads a structure from one metadata block only: the block list breaks off.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
