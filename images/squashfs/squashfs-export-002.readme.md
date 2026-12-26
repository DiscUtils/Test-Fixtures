# squashfs-export-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block.

SQUASHFS-EXPORT-002: export table absent (EXPORT clear, lookup_table_start=-1): no export ops.
A reader with the mistake wants an export table: refuses the volume.
On this image `export-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
