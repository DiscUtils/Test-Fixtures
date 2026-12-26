# xfs-4k-inv-metadir-002-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: The METADIR incompat bit (0x100 of sb_features_incompat) is set only on a v5 (CRC) superblock. The rest of the volume is sound.

The break: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `00000100`, was `00000000`.

Linux 7.3 mounts and reports nothing.
