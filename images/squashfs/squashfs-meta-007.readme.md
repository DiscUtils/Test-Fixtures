# squashfs-meta-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-META-007: flag NOD (bit 1) set: data blocks uncompressed (mksquashfs -noD); data blocks have bit 24 set.
A reader with the mistake decompresses blocks that are stored as they are: the reads fail.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
