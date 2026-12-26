# xfs-4k-inv-sb-004-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 6 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-004: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `b4b6`, was `b4b4`. The mistake it shows: takes the volume for one with checksums and reads the folders and extent trees behind headers that are too long: names and files are lost; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock has format version 6, which does not exist. The rest of the volume is sound.

The break: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `b4b6`, was `b4b4`.

Linux 7.3 refuses the volume. The kernel says: `Superblock has unknown features enabled or corrupted feature masks`. `xfs_repair` finds it and repairs it without a loss.
