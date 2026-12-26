# squashfs-sb-038

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block.

SQUASHFS-SB-038: Image from sqfstar (tar input): exportable defaults off, lookup_table_start is 0xFFFFFFFFFFFFFFFF and flag bit 7 clear.
A reader with the mistake wants an export table: refuses the volume.
On this image `export-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
