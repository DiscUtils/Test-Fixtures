# squashfs-diridx-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 301 inodes.

SQUASHFS-DIRIDX-009: Index as squashfs-tools-ng writes it: one index entry per directory header (every run, not per metadata block), count in inodex_count.
A reader with the mistake starts at the index entry above the wanted name: names below it are not found.
On this image `index-too-far` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
