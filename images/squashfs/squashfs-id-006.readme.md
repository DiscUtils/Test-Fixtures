# squashfs-id-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 512 inodes, 1 fragment block, an export table.

SQUASHFS-ID-006: id table compressed (NOID clear, id metadata blocks with header bit 15 clear).
A reader with the mistake takes every block of the id table for stored: other owners.
On this image `id-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
