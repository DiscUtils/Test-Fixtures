# squashfs-sb-050

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 65535 inodes.

SQUASHFS-SB-050: no_ids = 65535 (u16 maximum): an id table of 65535 distinct ids in 32 metadata blocks.
A reader with the mistake takes the count for a signed number: refuses the volume.
On this image `counts-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
