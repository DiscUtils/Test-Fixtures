# xfs-4k-inv-sb-013-0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-013: Superblock 0, byte 102 (byte 102 of the image), 2 bytes: `0400`, was `0200`. The mistake it shows: Nothing differs in the files or folders: a reader that takes 1024 looks for the group headers in the wrong place; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock states sectors of 1024 bytes, but the shift that goes with them is that of 512. The rest of the volume is sound.

The break: Superblock 0, byte 102 (byte 102 of the image), 2 bytes: `0400`, was `0200`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
