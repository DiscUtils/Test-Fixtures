# squashfs-val-owner-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 65535 inodes, 11 fragment blocks, an export table.

SQUASHFS-VAL-OWNER-003: no_ids = 65535 (largest u16 value the reader accepts): 32 index words, last block partial (8188 payload bytes).
A reader with the mistake takes the count for a signed number: refuses the volume.
On this image `counts-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
