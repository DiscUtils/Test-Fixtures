# xfs-4k-inv-sb-025-0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-025: Superblock 0, byte 120 (byte 120 of the image), 1 byte: `0d`, was `0c`. The mistake it shows: A reader without this check (sb.blocksize) goes wrong a step later: [sb.inopblock] [sb.inopblock] 8 inodes in a block, shift 3 (274 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: sb_blocklog lies in 9..16 and sb_blocksize equals 1 << sb_blocklog. The rest of the volume is sound.

The break: Superblock 0, byte 120 (byte 120 of the image), 1 byte: `0d`, was `0c`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
