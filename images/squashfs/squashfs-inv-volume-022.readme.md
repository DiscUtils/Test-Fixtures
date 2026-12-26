# squashfs-inv-volume-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block.

Break of SQUASHFS-INV-VOLUME-022 (the export flag (bit 7) agrees with lookup_table_start: set when an export table exists, clear when the start is the invalid-block value): set sb flags=|0x80.
A reader with the mistake looks for a table that is not there and refuses the volume, which Linux reads.
On this image `export-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
