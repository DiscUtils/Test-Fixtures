# xfs-4k-inv-sb-084-0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-084: Superblock 0, byte 122 (byte 122 of the image), 1 byte: `0a`, was `09`. The mistake it shows: One that checks nothing and takes sizes from the superblock's shifts: /cases/c0/n000 appears, which the volume does not have; /cases/c0/n001 appears, which the volume does not have (354 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: sb_inodelog lies in XFS_DINODE_MIN_LOG..XFS_DINODE_MAX_LOG and sb_inodesize equals 1 << sb_inodelog. The rest of the volume is sound.

The break: Superblock 0, byte 122 (byte 122 of the image), 1 byte: `0a`, was `09`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
