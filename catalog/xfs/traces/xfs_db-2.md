# Trace: xfs_db navigation and field edits per structure (agf .. metadir)

Source: xfsprogs-dev v7.3.0 (`X:` = xfsprogs-dev). Companion of xfs_db.md (flags, `write` modes, `crc`, `-x`; read it first). All claims are `source`-read, not run. What was not read is `unobserved`.

Common: every row below is a v5 row of the type table `__typtab_crc` (X:db/type.c:77-129) unless said. The v4 table `__typtab` (type.c:~40-75) has no verifier ops and `TYP_F_NO_CRC_OFF` on every row, so on v4 no CRC is recomputed. `__typtab_spcrc` (type.c:131-183) differs only in the inobt/finobt fields (`inobt_spcrc_hfld`, `finobt_spcrc_hfld`: sparse-inode records). Rows whose CRC offset is a plain number (`XFS_AGF_CRC_OFF`, `XFS_BTREE_SBLOCK_CRC_OFF`, ...) are recomputed by the buffer's write verifier, or by `xfs_verify_recalc_crc` for `write -d`. Rows with `TYP_F_CRC_FUNC` use their own `set_crc` (inode, dir3, attr3, dqblk). Edit protocol and CRC rule: xfs_db.md `xfs_db:build-routes`.

## xfs_db:agf
- X:db/agf.c:23-24 `agf [agno]` (argmax 1): agno >= sb_agcount gives "bad allocation group number" and no move (agf.c:96-99); no argument uses `cur_agno` or 0 (:101-102). `set_cur(&typtab[TYP_AGF], XFS_AG_DADDR(mp, agno, XFS_AGF_DADDR(mp)), XFS_FSS_TO_BB(mp,1), DB_RING_ADD)` (:104-106): one sector, sector 1 of the AG.
- Fields (agf.c:34-64, names without `agf_`): magicnum versionnum seqno length bnoroot cntroot rmaproot refcntroot bnolevel cntlevel rmaplevel refcntlevel rmapblocks refcntblocks flfirst fllast flcount freeblks longest btreeblks uuid lsn crc. The root fields link to types bnobt, cntbt, rmapbt, refcntbt (`addr bnoroot`).
- v5 row: `xfs_agf_buf_ops`, CRC at XFS_AGF_CRC_OFF (type.c:78-79). Default `write` and `write -d`: valid CRC. `-c`: stale CRC. `crc -i`: CRC+1. v4: no CRC.
- Only that AG's AGF is touched (no mirror).

## xfs_db:agi
- X:db/agi.c:23 `agi [agno]`, same guards (agi.c:82-90); sector 2 (`XFS_AGI_DADDR`, :92-94), one sector.
- Fields (agi.c:32-54): magicnum versionnum seqno length count root level freecount newino dirino `unlinked[0..63]` (array of XFS_AGI_UNLINKED_BUCKETS, :43) uuid crc pad32 lsn free_root free_level ino_blocks fino_blocks. `root` links to inobt, `free_root` to finobt, `newino` and `dirino` to inode; `unlinked[i]` is the unlinked-list bucket.
- v5 row `xfs_agi_buf_ops`, XFS_AGI_CRC_OFF (type.c:82-83). CRC behaviour as agf.

## xfs_db:agfl
- X:db/agfl.c:24 `agfl [agno]`, sector 3 (`XFS_AGFL_DADDR`, :102-104). v5 hfld `agfl_crc_hfld` (:32): fields magicnum seqno uuid lsn crc then array `bno` (agfl.c:44-52, count = `libxfs_agfl_size(mp)` :61). The v4 hfld has only the `bno` array from offset 0 (:38-40): no header, no CRC.
- v5 row `xfs_agfl_buf_ops`, XFS_AGFL_CRC_OFF (type.c:80-81): the CRC is in the header. `unobserved`: whether `bno` array indices are 0- or 1-based. AGF flfirst/fllast/flcount are in the AGF (agf.c:56-58): edit both for a consistent or inconsistent list.

## xfs_db:bnobt
- No own command: `agf k` then `addr bnoroot` (field link TYP_BNOBT, agf.c:38), or `fsblock`/`daddr` then `type bnobt`. `unobserved`: addr.c body (how the AG block number becomes a daddr).
- v5 row `bnobt_crc_hfld`, `xfs_bnobt_buf_ops`, XFS_BTREE_SBLOCK_CRC_OFF (type.c:90-91); v4 `bnobt_hfld`, no ops (type.c:51). Short-form block fields (btblock.c:461-501 pattern): magic level numrecs leftsib rightsib; v5 adds bno lsn uuid owner crc; `recs[i].startblock`, `recs[i].blockcount` (btblock.c:670-673), keys, ptrs.
- A default `write` runs the libxfs verifier on write and may refuse a block that fails it (`unobserved` which checks): use `-d` or `-c` for crafted values.

## xfs_db:cntbt
- `agf k`, `addr cntroot` (agf.c:39, TYP_CNTBT). v5 `cntbt_crc_hfld`, `xfs_cntbt_buf_ops`, SBLOCK CRC (type.c:92-93). Record fields `cntbt_rec_flds` (btblock.c:732); `unobserved` exact names and order.

## xfs_db:inobt
- `agi k`, `addr root` (agi.c:38, TYP_INOBT). Rows: v4 type.c:60, v5 type.c:107-108 (`inobt_crc_hfld`, `xfs_inobt_buf_ops`, SBLOCK CRC), spcrc type.c:161-162.
- Record fields (btblock.c:592-596): `startino` (link to inode), `freecount`, `free` (64-bit mask). The sparse variant `inobt_sprec_flds` (btblock.c:599) is used only in the spcrc table: `unobserved` its names.
- Block header: level numrecs leftsib rightsib (+ v5 bno lsn uuid owner crc) (btblock.c:461-488).

## xfs_db:finobt
- `agi k`, `addr free_root` (agi.c:49, TYP_FINOBT). Rows: v4 type.c:70, v5 type.c:122-123, spcrc :176-177; `xfs_finobt_buf_ops`, SBLOCK CRC. Fields as inobt. Exists only with the finobt feature.

## xfs_db:bmbt
- Inode-rooted: `inode N`, fields `u.bmbt.*` (inode_u_flds, inode.c:216, FLDT_BMROOTD); attr fork `a.bmbt` (inode.c:232, FLDT_BMROOTA). The root sits in the inode literal area, so a write is a write of the inode buffer (`xfs_inode_set_crc`, see xfs_db.md `xfs_db:inode`). Extent lists: `u.bmx[i]` and `a.bmx[i]` (inode.c:217-218, 233-234; record fields `bmapbtd_rec_flds` btblock.c:426, exact names `unobserved`).
- Block level: `inode N`, `addr u.bmbt.ptrs[1]`, type `bmapbtd` (data) or `bmapbta` (attr). v5 rows `bmapbtd_crc_hfld` and `bmapbta_crc_hfld`, `xfs_bmbt_buf_ops`, XFS_BTREE_LBLOCK_CRC_OFF (type.c:86-89). Fields (btblock.c:356-376): magic level numrecs leftsib rightsib bno lsn uuid owner crc recs keys ptrs. The owner is an inode number.
- Inode core edits: `core.format` (names dev local extents btree uuid meta_btree, inode.c:253-255), `core.nextents`, `core.size`, `core.nblocks`, `core.forkoff`, `core.aformat` (inode.c:95,111,123-124,127,136-137).

## xfs_db:attr
- Navigation: `inode N` then `ablock <filoff>` (block.c:36-37, one argument: file offset in the attr fork); fallback `fsblock`/`daddr` then `type attr3` (v5) or `attr` (v4). `unobserved`: exact type assignment of `ablock` (block.c:72-143 only partly read).
- Shortform: in the inode literal area, `a.sfattr.*` (inode.c:235, FLDT_ATTRSHORT): `hdr.totsize`, `hdr.count` (attrshort.c:31-33), entries `namelen valuelen flags nameval` (`unobserved` exact names). Edit: `inode N` + `write a.sfattr.hdr.count <n>`; the CRC is the inode CRC. Local or not: `core.aformat`, `core.forkoff` (rules 5).
- Leaf and node blocks (v5 `attr3`, attr.c:558-599): `hdr.info.*` (forw back magic; v5 adds crc blkno lsn uuid owner), `hdr.count`, `hdr.usedbytes`, `hdr.firstused`, `hdr.holes`, `hdr.freemap[i].base` and `.size`, `entries[i].hashval .nameidx .flags` (flag bits incomplete root secure local parent), `nvlist[i].valuelen .namelen .name .value` or remote `valueblk .valuelen .namelen .name` (attr.c:72-133, 584-590). Node: `btree[i].hashval .before`, `hdr.count .level` (attr.c:140-149).
- Remote value block: type `attr3` with the remote header (FLDT_ATTR3_REMOTE_HDR) and `data` (attr.c:569-571). On v4 it is raw `data`: `type data`, byte-exact.
- CRC: `xfs_attr3_set_crc` (attr.c:630) picks the offset by magic: attr3 leaf (XFS_ATTR3_LEAF_CRC_OFF), da3 node (XFS_DA3_NODE_CRC_OFF), remote (XFS_ATTR3_RMT_CRC_OFF); any other magic prints "Unknown attribute buffer type!" and recomputes nothing. A remote value over several blocks: per-buffer recompute, `unobserved`.

## xfs_db:dquot
- X:db/dquot.c:118 `dquot [-u|-g|-p] <id>` (default -u :124; bad option "bad option for dquot command" :147; exactly one id :153-156). Loads the quota inode of that type (`dqtype_to_inode` :84: with metadir `libxfs_dqinode_load_parent` then `libxfs_dqinode_load`, else the sb quota inode fields). "no ... quota inode present" if 0 or NULLFSINO (:159-162). Block = id / (blocksize / sizeof(xfs_dqblk)), offset = id % that (:168-170); "no ... quota data for id" if unmapped (:176-179). Sets TYP_DQBLK at the block with `dquot_buf = 1`, cursor on one xfs_dqblk (:180-183).
- Fields (dquot.c:38-75): `diskdq` (the dqblk level) holding `magic version type id blk_hardlimit blk_softlimit ino_hardlimit ino_softlimit bcount icount itimer btimer iwarns bwarns rtb_hardlimit rtb_softlimit rtbcount rtbtimer rtbwarns`, and v5 `crc lsn uuid` (dquot.c:38-43).
- CRC: v5 row `TYP_F_CRC_FUNC` with `xfs_dquot_set_crc` (type.c:105-106): asserts `dquot_buf`, recomputes over one xfs_dqblk at XFS_DQUOT_CRC_OFF (dquot.c:189-196); write_cur calls it for dquot buffers (io.c:535-537). A dqblk reached by `inode <quotaino>` + `dblock 0` (inode_next_type gives TYP_DQBLK, inode.c:740-743) does not set `dquot_buf`: `unobserved` what write_cur does then; use `dquot`. v4: `dqblk`, no CRC (type.c:59).

## xfs_db:rmapbt
- `agf k`, `addr rmaproot` (agf.c:40, FLDT_AGBLOCKNZ: 0 = no tree; TYP_RMAPBT). Named only in the v5 tables (`rmapbt`, type.c:94-95: `rmapbt_crc_hfld`, `xfs_rmapbt_buf_ops`, SBLOCK CRC); the v4 table has `{ TYP_RMAPBT, NULL }` (type.c:53): unreachable.
- Records (btblock.c:820-833): `startblock blockcount owner offset extentflag attrfork bmbtblock`; keys btblock.c:787. AGF `rmaplevel`, `rmapblocks` (agf.c:46,50).

## xfs_db:refcountbt
- `agf k`, `addr refcntroot` (agf.c:41, TYP_REFCBT); type name `refcntbt` (type.c:98-99), `xfs_refcountbt_buf_ops`, SBLOCK CRC; NULL in the v4 table (type.c:55). Records `startblock blockcount refcount cowflag` (btblock.c:966-973; cowflag shares a word with startblock, REFCNTBT_COWFLAG_BITOFF). AGF `refcntlevel`, `refcntblocks` (agf.c:47-55).

## xfs_db:rtbitmap
- Classic (no rtgroups): the bitmap is inode `sb.rbmino`; `inode <rbmino>`, `dblock <n>` gives TYP_RTBITMAP (inode.c:734-735): `handle_text`, no fields, no CRC (type.c:64,113). Byte-exact edits (`write fill`, data mode); `write -d` refused on v5 for NO_CRC_OFF types (write.c:128-133, see xfs_db.md).
- rtgroups (v5, metadir): `inode <ino>`, `dblock <n>` gives TYP_RGBITMAP when `core.metatype` is XFS_METAFILE_RTBITMAP (inode.c:722-723): name `rgbitmap`; fields `magicnum crc owner bno lsn uuid` then `words[]` (rtgroup.c:117-126); `xfs_rtbitmap_buf_ops`, XFS_RTBUF_CRC_OFF (type.c:124-125): CRC recomputed on default and `-d` writes. Words per block = (blocksize - sizeof(xfs_rtbuf_blkinfo)) / 8 (rtgroup.c:103-114).
- The rt data blocks are on the rt device (`-R`; `daddr -r`).

## xfs_db:rtsummary
- Classic: inode `sb.rsumino` -> TYP_RTSUMMARY (inode.c:736-737), no CRC. rtgroups: metatype RTSUMMARY -> TYP_RGSUMMARY, `rgsummary` with the same header as rgbitmap (rtgroup.c:137-146), `xfs_rtsummary_buf_ops`, XFS_RTBUF_CRC_OFF (type.c:126-127).

## xfs_db:rtsb
- X:db/rtgroup.c:26 `rtsb` (argmax 0), registered only when `xfs_has_rtgroups(mp)` (:32). `set_rt_cur(&typtab[TYP_RTSB], XFS_RTSB_DADDR, XFS_FSB_TO_BB(mp,1), ...)` (:89): the first block of the rt device; cur_agno cleared (:86). Fields (rtgroup.c:39-44): `magicnum crc pad fname uuid meta_uuid`. v5 row `rtsb_hfld`, `xfs_rtsb_buf_ops`, XFS_SB_CRC_OFF (type.c:115-116). `unobserved`: behaviour without `-R`.
- A plain `write` on `sb 0` does not touch the rtsb (the rtsb copy is made by the uuid path, xfs_db.md `xfs_db:uuid`), so the two can be made to disagree.

## xfs_db:rtrmapbt
- Inode-rooted, rtgroups only: `inode <rtrmap ino>`; root `u.rtrmapbt` (inode.c:238, FLDT_RTRMAPROOT; applies when `core.metatype` is RTRMAP, inode.c:891). `dblock n` gives TYP_RTRMAPBT (inode.c:726-727), row `rtrmapbt` (type.c:96-97), `xfs_rtrmapbt_buf_ops`, XFS_BTREE_LBLOCK_CRC_OFF (long-form). Records (btblock.c:913-926): `startblock` (FLDT_RGBLOCK) `blockcount owner offset extentflag attrfork bmbtblock`. NULL in the v4 table (type.c:54).

## xfs_db:rtrefcountbt
- As rtrmapbt: `u.rtrefcbt` (inode.c:240; metatype RTREFCOUNT, inode.c:906); `dblock n` gives TYP_RTREFCBT (inode.c:728-729); name `rtrefcntbt` (type.c:100-101), `xfs_rtrefcountbt_buf_ops`, LBLOCK CRC. Records `startblock` (FLDT_CRGBLOCK) `blockcount refcount cowflag` (btblock.c:1010-1017).

## xfs_db:metadir inodes
- `core.metatype` (FLDT_DINODE_METATYPE, inode.c:100) shares the offset of the old `onlink`/`nlinkv1` (inode.c:96-98), chosen by count functions (`inode_core_metatype_count`, inode.c:472): shown only on a metadir inode. Names from `metatype_name[]` (inode.c:306-308, ends rtsummary rtrmap rtrefcount). `core.flags2` has a `metadata` bit (XFS_DIFLAG2_METADATA, inode.c:215). Reach by inode number: `sb 0`, `print metadirino`, `inode <ino>`; a directory's `dblock` gives `dir3`.
- `inode_next_type` (inode.c:706): S_IFDIR -> TYP_DIR2, S_IFLNK -> TYP_SYMLINK; S_IFREG with rtgroups: metatype user/group/project quota -> TYP_DQBLK, RTBITMAP -> RGBITMAP, RTSUMMARY -> RGSUMMARY, RTRMAP -> RTRMAPBT, RTREFCOUNT -> RTREFCBT, else DATA (:714-732); without rtgroups it compares the inode with `sb_rbmino`, `sb_rsumino` (:734-737), and the quota inodes -> DQBLK (:740-743).
- Edits: the inode CRC is recomputed (xfs_db.md); `core.format meta_btree` (inode.c:254) for a btree-format metafile; changing `core.metatype` changes what `dblock` selects. `unobserved`: db/namei.c `path` resolution of metadir paths; the metadir tree itself belongs to the reader traces.

## xfs_db:write -d per structure
| type (v5 name) | CRC recompute on default and -d write | with -c |
|---|---|---|
| agf, agi, agfl | verifier or `xfs_verify_recalc_crc` at XFS_AG*_CRC_OFF (type.c:78-83) | stale |
| bnobt cntbt inobt finobt rmapbt refcntbt | XFS_BTREE_SBLOCK_CRC_OFF | stale |
| bmapbtd bmapbta rtrmapbt rtrefcntbt | XFS_BTREE_LBLOCK_CRC_OFF | stale |
| inode | `xfs_inode_set_crc` | stale |
| dir3 | `xfs_dir3_set_crc` | stale |
| attr3 | `xfs_attr3_set_crc` (by magic, attr.c:630) | stale |
| dqblk | `xfs_dquot_set_crc` (needs `dquot_buf`) | stale |
| symlink | XFS_SYMLINK_CRC_OFF | stale |
| rgbitmap rgsummary | XFS_RTBUF_CRC_OFF | stale |
| sb, rtsb | XFS_SB_CRC_OFF | stale |
| data, text, classic rtbitmap/rtsummary | none; `-d` refused on v5 | no CRC |
- `inodata` and `log` have no handler and no fields (type.c:61,63).

## Not read (unobserved)
- db/addr.c body, db/block.c ablock/dblock details beyond xfs_db.md, db/bmap.c, db/namei.c, the libxfs verifier checks that can refuse a default `write`, and the exact field-name spellings marked above.
