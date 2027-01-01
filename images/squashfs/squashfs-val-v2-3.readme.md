# squashfs-val-v2-3

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, lzo, 131072-byte blocks, 10 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-010: Directory listing in compressed versus uncompressed directory metadata blocks [lzo].
A reader with the mistake of SQUASHFS-VAL-DIR-010 takes every block of the listings for stored: the names are lost.
On this image `dir-always-raw` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-COMPRESS-014 has no lzo decoder (compression id 3): refuses a volume that Linux reads.
On this image `no-lzo-decoder` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
