# squashfs-dev-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-DEV-014: device major above 0xfff or minor above 0xfffff: the stored rdev of mksquashfs's truncation code (0x105 for major 4097, minor 1048581; no real device node or pseudo definition reaches that code; a sqfstar tar entry with these numbers reaches its minor branch and writes 0x00100105, not 0x105) is the same word as the low 32 bits of st_rdev that tools-ng stores; sqfstar, given a tar entry with major 4097 minor 5, stores 0x100105 (1:261) without a warning.
A reader with the mistake takes the word for major << 20 | minor: 0:261 for 1:5.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
