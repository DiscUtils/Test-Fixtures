# squashfs-val-compress-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 262144-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-COMPRESS-004: xz dictionary_size of form 2^n+2^(n+1) (e.g. 196608): accepted by kernel.
A reader with the mistake takes only powers of two for a dictionary size: refuses the volume.
On this image `dictionary-power` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
