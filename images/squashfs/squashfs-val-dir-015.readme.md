# squashfs-val-dir-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 769 inodes, an export table.

SQUASHFS-VAL-DIR-015: Index names are first names of the header opening in each indexed block: lookup of a name before, between and after the index names; stops at the first index name greater than the target.
A reader with the mistake starts at the index entry above the wanted name: names below it are not found.
On this image `index-too-far` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
