# squashfs-inv-volume-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-010: set sb no_ids=0. The mistake it shows: gives all files to root. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-010 (no_ids (superblock, u16 at offset 26) is at least 1. Exceptions: the writer-made image with 65536 distinct ids (SQUASHFS-OWNER-006) stores 0 in the 16-bit field, and a gensquashfs or tar2sqfs image cut off before the final superblock write stores 0 (SQUASHFS-SB-061)): set sb no_ids=0.
A reader with the mistake gives all files to root.
On this image `none-is-none` (other data) of `wrongreaders.py` differs from Linux.
