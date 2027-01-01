# squashfs-val-shared-4

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 10 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-DIR-010: Directory listing in compressed versus uncompressed directory metadata blocks [gzip].
A reader with the mistake takes every block of the listings for stored: the names are lost.
On this image `dir-always-raw` (other data) of `wrongreaders.py` differs from Linux.
