# squashfs-val-owner-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4097 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-005: id table with mixed blocks: one metadata block compressed, another stored raw because compression did not shrink it (NOID clear, header bit 15 set on the raw block only).
A reader with the mistake takes every block of the id table for compressed or for stored: other owners, or an error.
On this image `id-never-raw` (refuses what Linux reads) and `id-always-raw` (other data) of `wrongreaders.py` differs from Linux.
