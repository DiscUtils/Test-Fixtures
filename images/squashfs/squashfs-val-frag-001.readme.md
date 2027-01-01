# squashfs-val-frag-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-FRAG-001: Fragment entry whose fragment block is stored compressed: size bit 24 clear, size = compressed length (< block size).
A reader with the mistake goes by nothing but the block's own bytes: gives stored bytes, or fails.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
