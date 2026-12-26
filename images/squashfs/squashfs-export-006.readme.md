# squashfs-export-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3001 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-006: export table with many inodes (several metadata blocks, partial last block).
A reader with the mistake looks for all entries in the first metadata block: handles from 1025 on fail.
On this image `export-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
