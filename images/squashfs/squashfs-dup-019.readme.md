# squashfs-dup-019

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-DUP-019: reader-only: two file inodes with partially overlapping fragment ranges in one fragment block.
A reader with the mistake looks for each tail behind the tail before: other bytes.
On this image `tails-in-order` (other data) of `wrongreaders.py` differs from Linux.
