# xfs-4k-inv-inv-dir-019-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The last leaf block of a folder's hash table names itself as the next one. The rest of the volume is sound.

The break: Da child 8388609, byte 0 (byte 78831616 of the image), 4 bytes: `00800001`, was `00000000`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.
