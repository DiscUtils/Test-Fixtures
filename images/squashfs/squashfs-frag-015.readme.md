# squashfs-frag-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-015: Two files with identical tail ends share one fragment location (same fragment index and offset in both inodes).
A reader with the mistake looks for each tail behind the tail before: the second file ends in other bytes.
On this image `tails-in-order` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
