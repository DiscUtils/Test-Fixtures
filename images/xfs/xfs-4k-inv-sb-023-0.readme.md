# xfs-4k-inv-sb-023-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v4 superblock (sb_versionnum low nibble 4) sb_features_compat, sb_features_ro_compat and sb_features_incompat are zero. The rest of the volume is sound.

The break: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `00000001`, was `00000000`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.
