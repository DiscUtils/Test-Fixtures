# squashfs-inv-volume-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, 2 attribute lists.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-013: set id:0 id=0x7a1; set word:id:0 word=+1. the first number is 0x7a1, so that the two bytes read as a stored block of 8576. The mistake it shows: reads the block from its second byte on: every owner is made of bytes of two. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-013 (The id index table and each id metadata block it points at are readable): set id:0 id=0x7a1; set word:id:0 word=+1. the first number is 0x7a1, so that the two bytes read as a stored block of 8576.
A reader with the mistake reads the block from its second byte on: every owner is made of bytes of two.
On this image `metadata-any-length` (other data) of `wrongreaders.py` differs from Linux.
