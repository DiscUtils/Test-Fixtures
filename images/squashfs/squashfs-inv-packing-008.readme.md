# squashfs-inv-packing-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-PACKING-008: bytes raw:556 0c80591b00005a1b00005b1b0000; set word:id:0 word=556. the header is that of the id table's block, whose place is behind bytes_used. The mistake it shows: reads the owners from behind the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-PACKING-008 (A metadata block header (2 bytes) read at a stored offset lies inside the image: the header ends at or before bytes_used (index + 2 <= bytes_used). The test that a block's body also ends inside the image (index + length <= bytes_used; data, fragment and table blocks) is SQUASHFS-INV-PACKING-011): bytes raw:556 0c80591b00005a1b00005b1b0000; set word:id:0 word=556. the header is that of the id table's block, whose place is behind bytes_used.
A reader with the mistake reads the owners from behind the volume.
On this image `used-ignored` (other data) of `wrongreaders.py` differs from Linux.
