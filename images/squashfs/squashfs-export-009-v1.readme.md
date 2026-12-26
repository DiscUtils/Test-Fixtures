# squashfs-export-009-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1025 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-009: export table uncompressed versus compressed: no flag, follows the metadata block header.
A reader with the mistake takes every block of the table for compressed or for stored: the handles open nothing or other files.
On this image `export-always-raw` (refuses what Linux reads) and `export-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
