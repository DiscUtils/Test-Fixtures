# squashfs-val-compress-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-015: The options block of the xz compressor is 16 bytes long, not 8; the first 8 bytes are the known options.
A reader with the mistake wants an xz options block of 8 bytes: refuses the longer one.
On this image `options-eight` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
