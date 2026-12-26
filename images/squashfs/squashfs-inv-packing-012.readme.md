# squashfs-inv-packing-012

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 16384-byte blocks, 3 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-PACKING-012 (A compressed block holds a valid stream for its compressor (gzip, xz, lzo, lz4, zstd); a corrupt stream or decoder error fails the read with -EIO): bytes block:/f:0 ffff.
A reader with the mistake gives the compressed bytes as the file's data.
On this image `raw-when-broken` (other data) of `wrongreaders.py` differs from Linux.
