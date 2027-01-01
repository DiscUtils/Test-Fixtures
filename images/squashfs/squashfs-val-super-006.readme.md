# squashfs-val-super-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SUPER-006: Container larger than bytes_used with trailing data after the filesystem.
A reader with the mistake wants the disk to end at bytes_used: refuses the volume.
On this image `no-padding` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
