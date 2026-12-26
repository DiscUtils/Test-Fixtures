# squashfs-meta-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-META-008: flag NOF (bit 3) set: fragment blocks and fragment table uncompressed (mksquashfs -noF).
A reader with the mistake takes every metadata block for compressed: refuses the volume.
On this image `meta-never-raw` (refuses what Linux reads) and `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
