# squashfs-meta-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-META-002: metadata block header bit 15 set (0x8000|n), n<8192: stored uncompressed because compression did not shrink it; SQUASHFS-META-005: flag NOI (bit 0) set: inode and directory metadata blocks stored uncompressed (mksquashfs -noI).
A reader with the mistake of SQUASHFS-META-002 takes every metadata block for compressed: refuses the volume, or the objects in the raw block fail.
On this image `meta-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-META-005 takes every metadata block for compressed: refuses the volume.
On this image `meta-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
