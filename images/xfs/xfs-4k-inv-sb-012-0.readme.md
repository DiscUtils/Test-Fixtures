# xfs-4k-inv-sb-012-0

**Facts** (generated from the build log and the tally): a 130944 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-012: Superblock 0, byte 4 (byte 4 of the image), 4 bytes: `00002000`, was `00001000`. The mistake it shows: counts in blocks of 8192 bytes: it takes the folder `decoy` for the root, so every other name is gone and the files in it are not readable or hold wrong bytes; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock states blocks of 8192 bytes, but the shift that goes with them is that of 4096. The rest of the volume is sound.

The break: Superblock 0, byte 4 (byte 4 of the image), 4 bytes: `00002000`, was `00001000`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
