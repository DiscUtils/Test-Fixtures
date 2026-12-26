# squashfs-inv-volume-019-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 8192-byte blocks, 3 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-019: set sb block_size=8192. the size is doubled, not 98304. The mistake it shows: counts in blocks of 8192 bytes: the second block's data is where the third's should be, which is lost. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-019 (block_size equals 1 << block_log): set sb block_size=8192. the size is doubled, not 98304.
A reader with the mistake counts in blocks of 8192 bytes: the second block's data is where the third's should be, which is lost.
On this image `block-size-any` (other data) of `wrongreaders.py` differs from Linux.
