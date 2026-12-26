# squashfs-comp-029

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-029: compression id and options block of different compressors, in the pairs the kernel accepts: id 4 (xz) with a gzip-style 8-byte block whose first word is a valid dictionary shape, and id 1/3/6 (gzip, lzo, zstd) with an xz-style block; the block is parsed by the id's compressor (xz validates, gzip/lzo/zstd ignore).
A reader with the mistake checks the options against the compressor's own form: refuses the volume.
On this image `dictionary-is-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
