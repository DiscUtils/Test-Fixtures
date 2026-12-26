# xfs-4k-inv-sb-003-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 3 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-003: Inode 128 (`/`), byte 100 (byte 32868 of the image), 29 bytes: `0000000000000080...00850167 (29 bytes)`, was `0400000000800500...00008401 (29 bytes)`. Inode 128 (`/`), byte 56 (byte 32824 of the image), 8 bytes: `000000000000001d`, was `0000000000000034`. Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `0003`, was `b4b4`. The mistake it shows: takes the volume for version 4 and finds an empty root folder: f and g are missing; right is a refusal.

The superblock has format version 3, and the root folder has the form of that time. The rest of the volume is sound.

The break: Inode 128 (`/`), byte 100 (byte 32868 of the image), 29 bytes: `0000000000000080...00850167 (29 bytes)`, was `0400000000800500...00008401 (29 bytes)`. Inode 128 (`/`), byte 56 (byte 32824 of the image), 8 bytes: `000000000000001d`, was `0000000000000034`. Superblock 0, byte 100 (byte 100 of the image), 2 bytes: `0003`, was `b4b4`.

Linux 7.3 refuses the volume. The kernel says: `Superblock has unknown features enabled or corrupted feature masks`. `xfs_repair` finds it, and its repair throws data away.

The form of the folder is made by hand after the IRIX format; no such volume was at hand to compare it with.
