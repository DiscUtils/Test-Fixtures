# squashfs-dup-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-DUP-013: two files with identical full blocks but different tails: blocks shared, tails distinct.
A reader with the mistake looks for each file's blocks behind those of the file before: the second file's block is wrong.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
