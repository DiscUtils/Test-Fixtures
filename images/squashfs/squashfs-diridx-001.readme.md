# squashfs-diridx-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 269 inodes, 1 fragment block, an export table.

SQUASHFS-DIRIDX-001: Extended directory with one index entry (i_count 1): index = listing byte position of the second header, start_block = directory block holding it, size = name_len-1, name = first entry name of that header.
A reader with the mistake starts at the index entry above the wanted name, or leaves the listing's own place out: names are not found.
On this image `index-too-far` (refuses what Linux reads) and `index-offset-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
