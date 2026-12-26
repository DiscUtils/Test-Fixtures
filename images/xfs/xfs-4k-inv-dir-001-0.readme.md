# xfs-4k-inv-dir-001-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: On a v4 filesystem whose directories carry an ftype byte, sb_versionnum has MOREBITSBIT set, sb_features2 has XFS_SB_VERSION2_FTYPE (0x200) set, and sb_bad_features2 equals sb_features2 (or is 0), so every reader decides ftype presence the same way. The rest of the volume is sound.

The break: Superblock 0, byte 202 (byte 202 of the image), 1 byte: `00`, was `02`.

Linux 7.3 refuses the volume. The kernel says: `correcting sb_features alignment problem`. `xfs_repair` finds it and repairs it without a loss.
