# squashfs-no-sparse

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, 1 fragment block, an export table.

One disk for 3 cases, each in the folder /cases/<ID>: zeros that are stored.
A reader with the mistake of SQUASHFS-SPARSE-013 takes the fragment block for one that is stored as it is: other bytes than zeros.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-014 takes the block for one that is stored as it is: other bytes than zeros.
On this image `data-always-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-017 expects each tail in a fragment: the end of the file is missing.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
