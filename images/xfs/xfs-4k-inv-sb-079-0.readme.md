# xfs-4k-inv-sb-079-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features ftype; an internal log of 4096 blocks, clean.

The volume breaks this rule: sb_features2 is 0 unless MOREBITSBIT is set in sb_versionnum. The rest of the volume is sound.

The break: Superblock 0, byte 200 (byte 200 of the image), 4 bytes: `00000200`, was `00000000`. Superblock 0, byte 204 (byte 204 of the image), 4 bytes: `00000200`, was `00000000`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.
