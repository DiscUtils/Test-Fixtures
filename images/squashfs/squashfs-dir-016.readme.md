# squashfs-dir-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 402 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-016: Directory listing crossing a directory metadata block boundary (the fixed part of an entry and its name split across two 8192-byte metadata blocks, right after a size-forced header).
A reader with the mistake reads an entry from one metadata block only: the listing breaks off at the block's end.
On this image `entry-in-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
