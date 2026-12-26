# squashfs-file-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 2 inodes, an export table.

SQUASHFS-FILE-023: Compressed block one byte smaller than block_size (largest size a writer keeps compressed) next to an incompressible block stored uncompressed.
A reader with the mistake takes no block for compressed: gives the stored bytes, one too few.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
