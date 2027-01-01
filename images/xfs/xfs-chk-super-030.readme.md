# xfs-chk-super-030

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 3 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-CHK-SUPER-030: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `0003` (the secondary of AG 1 holds `b4a4`). Inode 128 (`/`), byte 56 (byte 32824 of the image), 8 bytes: `000000000000001d`; byte 100 (byte 32868 of the image), 29 bytes: `0000000000000080020000000000000084016600000000000000850167`. The mistake it shows: A reader that does not check the version nibble reads the version 3 volume as version 4: the root folder is empty, f, g and company are missing.

The superblock says format version 3 (sb_versionnum 3, its feature bits cleared too), and the root folder's short-form data has a layout with 8-byte inode numbers and no offsets, so that a reader that takes the volume for version 4 reads the entry count 0 from the top byte of the parent number and finds the root empty. That layout is made up for the harm, not taken from an IRIX source; the case is the version number. It is XFS-INV-SB-003 break 0 again, built anew from its design after it had been merged into XFS-CHK-SUPER-026, a feature bit, which is another check.

The break: Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `0003` (the secondary of AG 1 holds `b4a4`). Inode 128 (`/`), byte 56 (byte 32824 of the image), 8 bytes: `000000000000001d`; byte 100 (byte 32868 of the image), 29 bytes: `0000000000000080020000000000000084016600000000000000850167`.

Linux 7.3 refuses the volume: `Superblock has unknown features enabled or corrupted feature masks`. xfs_repair finds the secondary superblock and rewrites the primary from it.
