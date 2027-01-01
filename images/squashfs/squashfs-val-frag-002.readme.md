# squashfs-val-frag-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-FRAG-002: Fragment entry whose fragment block is stored uncompressed: size bit 24 set, low 24 bits = stored length.
A reader with the mistake decompresses a fragment block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
