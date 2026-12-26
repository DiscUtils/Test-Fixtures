# squashfs-dup-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, an export table.

SQUASHFS-DUP-008: Duplicate files whose block lists contain holes (zero words) in both.
A reader with the mistake gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) and `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
