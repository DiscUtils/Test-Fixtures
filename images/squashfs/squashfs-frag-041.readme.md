# squashfs-frag-041

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 3 fragment blocks, an export table.

SQUASHFS-FRAG-041: fragment table whose start_block values are not ascending by index.
A reader with the mistake wants the fragment blocks in the order of their entries: refuses the volume.
On this image `fragments-ascend` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
