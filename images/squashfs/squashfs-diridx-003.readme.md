# squashfs-diridx-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 769 inodes, an export table.

SQUASHFS-DIRIDX-003: Extended directory with index entries for a listing over three or more directory metadata blocks (one entry per metadata block, index and start_block increasing).
A reader with the mistake starts at the index entry above the wanted name: names below it are not found.
On this image `index-too-far` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
