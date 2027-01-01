# squashfs-val-v4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, zstd, 131072-byte blocks, 10 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-010: Directory listing in compressed versus uncompressed directory metadata blocks [zstd].
A reader with the mistake of SQUASHFS-VAL-DIR-010 takes every block of the listings for stored: the names are lost.
On this image `dir-always-raw` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-COMPRESS-013 has no zstd decoder (compression id 6): refuses a volume that Linux reads.
On this image `no-zstd-decoder` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
