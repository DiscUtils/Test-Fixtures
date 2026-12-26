# squashfs-inv-volume-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1101 inodes, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-024: set inode:/ uid=2047 guid=5; set meta:id:0 header=0x9ffc. of the first of two blocks, 4 bytes shorter; the root's owner is the number that is gone. The mistake it shows: puts the blocks one after the other: the numbers from 2047 on are each the next one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-024 (each id table metadata block has an uncompressed length of 4 bytes times the ids that block holds (2048 ids per block, the last block the remainder); the header's stored size equals that length only when the block is stored uncompressed): set inode:/ uid=2047 guid=5; set meta:id:0 header=0x9ffc. of the first of two blocks, 4 bytes shorter; the root's owner is the number that is gone.
A reader with the mistake puts the blocks one after the other: the numbers from 2047 on are each the next one.
On this image `tables-concatenated` (other data) of `wrongreaders.py` differs from Linux.
