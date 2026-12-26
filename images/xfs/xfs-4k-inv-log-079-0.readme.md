# xfs-4k-inv-log-079-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-079: A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). Before that, xfs_db: `sb 0`, `write features_log_incompat 1`. In the first ATTRI item of the log, region 1, byte 0, 1 byte (byte 157462632 of the image): `00`, was `66`. The mistake it shows: [without log.attri-name] does not make this check: /filename has an attribute user.\x00ilename that is not its own. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An ATTRI name region passes xfs_attr_namecheck for the item's namespace: shorter than MAXNAMELEN (256), no NUL byte, and for a parent-pointer name also passes xfs_parent_namecheck (no '/'). The rest of the volume is sound.

The break: A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). Before that, xfs_db: `sb 0`, `write features_log_incompat 1`. In the first ATTRI item of the log, region 1, byte 0, 1 byte (byte 157462632 of the image): `00`, was `66`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xfs_attri_validate_name_iovec at line 961 of file fs/xfs/xfs_attr_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
