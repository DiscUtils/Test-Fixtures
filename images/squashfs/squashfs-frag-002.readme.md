# squashfs-frag-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-FRAG-002: fragments=0 with NO_FRAG (bit 4) clear: no file has a tail (only empty files and exact multiples of the block size).
A reader with the mistake reads a fragment table though the count is 0: refuses the volume.
On this image `fragment-table-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
