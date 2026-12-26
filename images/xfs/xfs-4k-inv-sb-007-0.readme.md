# xfs-4k-inv-sb-007-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-007: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `b4b4`, was `b4b5`. Superblock 0, byte 200 (byte 200 of the image), 4 bytes: `0000038a`, was `0000018a`. Superblock 0, byte 204 (byte 204 of the image), 4 bytes: `0000038a`, was `0000018a`. Superblock 0, byte 208 (byte 208 of the image), 56 bytes: `0000000000000000...00000000 (56 bytes)`, was `000000000000000f...00000000 (56 bytes)`. The mistake it shows: ignores the unknown bit and reads the heads of the blocks as too short: names in d are lost or wrong; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A version 4 superblock has an unknown bit in its second feature word: the blocks have the longer heads that go with it. The rest of the volume is sound.

The break: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `b4b4`, was `b4b5`. Superblock 0, byte 200 (byte 200 of the image), 4 bytes: `0000038a`, was `0000018a`. Superblock 0, byte 204 (byte 204 of the image), 4 bytes: `0000038a`, was `0000018a`. Superblock 0, byte 208 (byte 208 of the image), 56 bytes: `0000000000000000...00000000 (56 bytes)`, was `000000000000000f...00000000 (56 bytes)`.

Linux 7.3 refuses the volume. The kernel says: `Superblock has unknown features enabled or corrupted feature masks`. `xfs_repair` finds it and repairs it without a loss.
