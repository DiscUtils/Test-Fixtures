# squashfs-meta-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 514 inodes, 513 fragment blocks, an export table.

SQUASHFS-META-019: gaps between consecutive metadata blocks (reader follows start pointers) vs contiguous blocks (writers).
A reader with the mistake looks for the table's next block right behind the one before: reads the gap.
On this image `fragments-in-a-row` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
