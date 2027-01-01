# squashfs-grd-super-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4294967295 inodes, 1 fragment block.

SQUASHFS-GRD-SUPER-003: inode count 0xFFFFFFFF (u32 maximum) in an image without an export table: the kernel takes it as is.
A reader with the mistake takes the count for a signed number: refuses the volume.
On this image `counts-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
