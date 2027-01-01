# xfs-chk-super-026

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes, unknown_0x800; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-CHK-SUPER-026: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000008ea`, was `000000eb`. The mistake it shows: ignores the unknown bit and reads the inode number of each entry one byte early: names lead to nothing or to another file; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock has an unknown incompatible feature: an entry of a folder has a byte that no known feature announces. The rest of the volume is sound.

The break: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000008ea`, was `000000eb`.

Linux 7.3 refuses the volume. The kernel says: `Superblock has unknown incompatible features (0x800) enabled`.
