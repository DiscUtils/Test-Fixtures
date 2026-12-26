# squashfs-id-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes, 1 fragment block.

SQUASHFS-ID-010: id values 0, a typical id (1000) and 0xffffffff (u32 maximum) stored as le32 in the table.
A reader with the mistake takes an id for a signed number: the file of 4294967295 fails.
On this image `ids-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
