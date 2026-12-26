# xfs-4k-inv-attr-013-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v5 filesystem every remote attribute value block starts with an xfs_attr3_rmt_hdr with magic 'XARM' (0x5841524d), a valid CRC, rm_uuid equal to the filesystem UUID, rm_blkno equal to its own disk address, rm_owner equal to the owning inode, rm_offset equal to the value bytes held by the earlier blocks, and rm_bytes equal to the value bytes this block holds (at most blocksize - 56). The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 14, byte 0 (byte 57344 of the image), 4096 bytes: the block with the value of `/cases/XFS-INV-ATTR-013/g`, with the place of its own in byte 40. The hash or attribute block at filesystem block 14, byte 40 (byte 57384 of the image), 8 bytes: `0000000000000070`, was `00000000000000c0`.

Linux 7.3 mounts, and an access fails: reading the attribute `user.big` of `/cases/XFS-INV-ATTR-013/f` fails (EUCLEAN). The kernel says: `remote attribute header mismatch bno/off/len/owner (0x70/0x0/Oxfa0/0x84)`. `xfs_repair` changes nothing.
