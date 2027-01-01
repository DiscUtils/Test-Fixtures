# Trace: reader-kernel-file (Linux v7.3, fs/xfs)

Forms given here by their words and not by a number were cases until 2026-12-27; [reduced.tsv](../reduced.tsv) has the case that stays for each.

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`; "~" = within a few lines. EFSCORRUPTED is -EUCLEAN, EFSBADCRC a distinct code (user-space errno `unobserved`; both reach user space as an I/O-class error on the call that touched the structure).
No older era was asked for; older forms are `unobserved`. Standard host: CONFIG_XFS_DEBUG off (ASSERTs compile out).
Scope: data and attr fork mapping readers, bmbt verifiers, symlinks, special inodes. The inode-core fields other than those named here belong to reader-kernel-inode; shortform attr and dir contents to their own traces.
Not read in this unit (`unobserved`): the iomap/bmapi_read path that turns holes, unwritten and delalloc mappings into read data (zeros for holes and unwritten extents is standard VFS/iomap behaviour, not traced here); the mount-time inode reads (root, rt bitmap/summary, quota) beyond the shared `xfs_inode_from_disk` path; `xfs_verify_fsbno` internals.

## read path: inode load and outcome of a bad fork
- Inode cluster buffer read: `xfs_inode_buf_verify` (linux:fs/xfs/libxfs/xfs_inode_buf.c:44) checks, per inode in the cluster, `di_magic` ("IN"), `xfs_dinode_good_version`, and `di_next_unlinked` is NULLAGINO or a valid agino; failure = -EFSCORRUPTED for the whole cluster buffer (readahead variant returns -EIO silently). The per-inode content checks are NOT here; they are in `xfs_dinode_verify` run at inode instantiation.
- `xfs_inode_from_disk` (xfs_inode_buf.c:179): calls `xfs_dinode_verify` (:189); on a failing address, logs `xfs_inode_verifier_error` and returns -EFSCORRUPTED. So the inode cannot be instantiated: lookup, stat, open of that inode fail with EUCLEAN; the mount itself only refuses if the inode is one the mount needs (root, rt/metadir, quota; mount path `unobserved` here).
- If `di_mode == 0` (unused inode) it returns 0 right after reading `di_gen` (:205), with no fork parsing.
- Then `xfs_iformat_data_fork` (xfs_inode_fork.c:231) and, if `di_forkoff != 0`, `xfs_iformat_attr_fork` (:335). A failure of the attr fork parse destroys the data fork and fails the whole inode (xfs_inode_buf.c:265-268, `out_destroy_data_fork`). Inside `xfs_iformat_attr_fork` the attr fork is zapped (`xfs_ifork_zap_attr`, :370) but the error is still returned, so the inode load fails.
- Failures call `xfs_inode_mark_sick(ip, XFS_SICK_INO_CORE)` (health report only); no shutdown: the fs stays mounted (read-only or not as mounted).

## check: inode cluster buffer magic, version, next_unlinked
- linux:fs/xfs/libxfs/xfs_inode_buf.c:63-66 xfs_inode_buf_verify: bad `di_magic` or version (v1, v2, v3 valid per `xfs_dinode_good_version`) or bad `di_next_unlinked` -> -EFSCORRUPTED for the cluster; every inode of the cluster becomes unreadable (EUCLEAN on the read of the cluster buffer).
- v5 CRC of the inode itself is not checked here but in `xfs_dinode_verify` (see next check).

## check: dinode verify, v3 integrity and header (xfs_dinode_verify)
Outcome of every failing condition: -EFSCORRUPTED from `xfs_inode_from_disk` (see above); a write-side use (`xfs_inode_item.c:58`) is a shutdown, not a read path.
- :608 `di_magic != IN` -> fail.
- :612-622 `di_version >= 3`: needs `xfs_has_v3inodes` (superblock v5), CRC32C of the whole inode (`XFS_DINODE_CRC_OFF`, xfs_format.h:978) valid, `di_ino == ino`, `di_uuid == sb_meta_uuid`. Bad CRC, wrong ino or wrong uuid -> fail (EUCLEAN, not EFSBADCRC, here).
- :633-639 `di_metatype` (union with di_onlink on v1): v2 must have 0; v3 non-metadir inode must have 0.
- :641-644 `di_size` bit 63 set -> fail.
- :646-648 `mode != 0` and `xfs_mode_to_ftype(mode) == XFS_DIR3_FT_UNKNOWN` -> fail (file-type bits 0xF000 not one of FIFO 0x1000, CHR 0x2000, DIR 0x4000, BLK 0x6000, REG 0x8000, LNK 0xA000, SOCK 0xC000; setuid/sgid/sticky and permission bits are not checked here).
- :654-663 symlink or dir with `di_size == 0`: allowed only if `di_nlink == 0` (v2/v3) or `di_metatype == 0` (v1 onlink); else fail.
- :665 `xfs_dinode_verify_nrext64` (:513): NREXT64 flag needs `xfs_has_large_extent_counts` and `di_nrext64_pad == 0`; without the flag a v3 inode needs `di_v3_pad == 0`.
- :674 `mode != 0` and `nextents + naextents > nblocks` -> fail.
- :677 dir with `nextents > m_dir_geo->max_extents` -> fail.
- :680 `mode != 0` and `di_forkoff << 3 > sb_inodesize` -> fail.
- :685 `mode != 0`, `XFS_DIFLAG_REALTIME`, and no rt device mounted (`!m_rtdev_targp`) -> fail (so a realtime file on a volume mounted without rtdev= is unreadable: EUCLEAN on that inode, mount succeeds).
- :689 `xfs_dinode_verify_forkoff` (next check).
- :693-714 per-type format checks (check: special inode formats, check: dinode data fork format).
- :716-736 attr fork: `di_forkoff != 0` -> `xfs_dinode_verify_fork(ATTR_FORK)`; `di_forkoff == 0` -> `di_aformat` must be 0 or EXTENTS and attr extent count must be 0, else fail.
- :738 extent size hint checks (`xfs_inode_validate_extsize`, :829; hint flags only on dir/regular, hint multiple of block size or rt extent size, bounded) -> fail.
- :745 `di_version < 3` returns OK here: v1 and v2 inodes get no further checks.
- v3 only: :751-762 reflink/cowextsize flags need reflink; REFLINK only on regular files; REFLINK with REALTIME needs rtreflink; :764-775 cow extent size hint validation (zoned rtrmap exception); :778 bigtime flag needs `xfs_has_bigtime`; :782 `XFS_DIFLAG2_METADATA` -> `xfs_dinode_verify_metadir` (:535: metadir feature, v3, metatype < XFS_METAFILE_MAX, only dir or regular, `mode & 0777 == 0`, dmevmask and dmstate 0, uid and gid 0, mandatory diflags `XFS_METADIR_DIFLAGS` for dirs and `XFS_METAFILE_DIFLAGS` for files, no DAX); :789 unless data format is META_BTREE, `nextents + naextents == 0 && nblocks != 0` -> fail.

## check: dinode forkoff (xfs_dinode_verify_forkoff)
- linux:fs/xfs/libxfs/xfs_inode_buf.c:484. `di_forkoff == 0` -> OK. Otherwise by `di_format`: DEV -> `di_forkoff` must equal `roundup(sizeof(xfs_dev_t), 8) >> 3` = 1 (4-byte device number leaves forkoff 1, i.e. data fork 8 bytes); META_BTREE -> needs metadir and parent pointers, then as below; LOCAL, EXTENTS, BTREE -> `di_forkoff >= XFS_LITINO(mp) >> 3` fails; any other format (UUID 4, unknown) -> fail.
- XFS_LITINO = inodesize - 176 (v5, `sizeof(struct xfs_dinode)`) or inodesize - 100 (v4, `offsetof(di_crc)`) (xfs_format.h:1093 XFS_LITINO, :1089 XFS_DINODE_SIZE). Fork size macros: xfs_format.h:1101-1111 XFS_DFORK_DSIZE / ASIZE / MAXEXT (`forkoff*8` is the data size; attr size = LITINO - forkoff*8; max extents = size / 16).
- Outcome: EUCLEAN on that inode.

## check: dinode data and attr fork format (xfs_dinode_verify_fork)
Called for data fork when `mode & S_IFMT` is REG, LNK or DIR (xfs_inode_buf.c:705), and for the attr fork whenever `di_forkoff != 0` (:717). Fail = EUCLEAN on that inode.
- linux:fs/xfs/libxfs/xfs_inode_buf.c:377. `fork_size = XFS_DFORK_SIZE`, `di_nextents` from the data counter or attr counter (`xfs_dfork_nextents`; the width is 64-bit under NREXT64 else 32 (data) or 16 (attr)).
- Data fork only: dir with `0 < di_size <= fork_size` and format != LOCAL -> fail (:402-407). Symlink with `di_size <= fork_size` and format not EXTENTS and not LOCAL -> fail (:415-420) (BTREE symlink rejected). Any type with `di_size > fork_size` and format LOCAL -> fail (:427).
- By format: LOCAL: regular file data fork -> fail (:437); `di_nextents != 0` -> fail. EXTENTS: `di_nextents > fork_size / 16` -> fail (:443). BTREE: `di_nextents > xfs_iext_max_nextents` (2^48-1 large, 2^31-1 small data; 2^32-1 / 2^15-1 attr; xfs_format.h:1062-1065) -> fail. META_BTREE (5): needs metadir feature, `XFS_DIFLAG2_METADATA`, and metatype RTRMAP (needs rmapbt) or RTREFCOUNT (needs reflink) else fail. Any other value (DEV 0 on a regular file, UUID 4, 6 and up) -> fail (:477).
- Note: `fork_format` DEV for REG, LNK or DIR hits the default -> fail. Attr fork formats other than LOCAL, EXTENTS, BTREE (incl. 0 or 5) with `di_forkoff != 0` -> fail (attr fork has no `S_ISREG` local check beyond `whichfork == DATA`).
- Limits not checked here: di_nextents equal to the record count (extents format) is not compared; the loader uses `di_nextents` as the record count (next check).

## check: special inode (FIFO, CHR, BLK, SOCK) format
- linux:fs/xfs/libxfs/xfs_inode_buf.c:695-701 xfs_dinode_verify: `di_format != XFS_DINODE_FMT_DEV` -> fail (EUCLEAN). So an XFS-written fifo or socket must be DEV format (the stub the form "FIFO inode" claim "FIFO: extents format, nextents 0" is rejected by the v7.3 reader; `unobserved` whether older kernels wrote extents format; the stub's text is wrong for this reader).
- :692 `di_forkoff` for DEV must be exactly 1 or 0 (check: dinode forkoff).
- `di_size` and `di_nextents` are not verified for special files (no `xfs_dinode_verify_fork` call). `xfs_iformat_data_fork` (xfs_inode_fork.c:250-257) forces `i_disk_size = 0` in memory and takes `i_rdev` from the first 4 bytes of the data fork, big-endian (`xfs_dinode_get_rdev` xfs_format.h:1132; `xfs_to_linux_dev_t`: old/new device encoding is the kernel's `new_decode_dev` of the 32-bit value; the encoding of the 32-bit word is `unobserved` here). It also does not check `di_nblocks` beyond the generic `nextents + naextents > nblocks` rule (:674).
- Special files never read their fork contents beyond the 4 bytes; device number 0/0 is accepted (no check). No attr-fork restriction beyond forkoff==1 (data fork 8 bytes).
- mode 0 inode: accepted (:709 "Uninitialized inode ok"), instantiation stops at :205 (no fork parse).

## check: data fork dispatch (xfs_iformat_data_fork)
- linux:fs/xfs/libxfs/xfs_inode_fork.c:231. Sets `if_format = di_format`, `if_nextents`, `if_needextents = 1` for BTREE only (extents are read lazily on first access). Switch on `mode & S_IFMT`:
  - FIFO/CHR/BLK/SOCK: see above, returns 0.
  - REG/LNK/DIR: LOCAL -> `xfs_iformat_local(size = di_size)` then `xfs_ifork_verify_local_data`; EXTENTS -> `xfs_iformat_extents`; BTREE -> `xfs_iformat_btree`; META_BTREE with metatype RTRMAP/RTREFCOUNT -> rt btree loaders (rtgroup area, `unobserved` here); other formats -> -EFSCORRUPTED (:283-286).
  - any other mode (not reachable for nonzero mode after `xfs_dinode_verify`) -> -EFSCORRUPTED (:289).

## check: local fork size (xfs_iformat_local)
- linux:fs/xfs/libxfs/xfs_inode_fork.c:76. `size > XFS_DFORK_SIZE` -> warn "corrupt inode ... (bad size %d for local fork" and -EFSCORRUPTED (:87-96); mark sick CORE. Otherwise `xfs_init_local_fork` (:~40) copies `size` bytes; for a symlink one extra NUL byte is added in memory (`zero_terminate = S_ISLNK`, :52-62).
- For the attr fork `size` is `totsize` of the shortform header (`xfs_dfork_attr_shortform_size` :297).
- Followed by `xfs_ifork_verify_local_data` (:671): dir -> `xfs_dir2_sf_verify` (dir trace); symlink -> `xfs_symlink_shortform_verify` (next check); attr -> `xfs_ifork_verify_local_attr` (:706, `xfs_attr_shortform_verify`, attr trace). Failure -> -EFSCORRUPTED.

## check: symlink shortform (local symlink target)
- linux:fs/xfs/libxfs/xfs_symlink_remote.c:210 xfs_symlink_shortform_verify, called at inode load from `xfs_ifork_verify_local_data` (xfs_inode_fork.c:685-688): size 0 -> fail; `size < 0` or `size > XFS_SYMLINK_MAXLEN` (1024) -> fail; a NUL byte within the first `size - 1` bytes (`memchr(sfp, 0, size - 1)`) -> fail; (the byte after the target must be NUL: always true for the in-memory copy). Fail -> -EFSCORRUPTED at inode load: the symlink inode is unreadable (stat and readlink fail with EUCLEAN), directory listing of its parent still works.
- Note: the NUL check covers `size - 1` bytes, so a NUL as the very last target byte is not rejected here.
- Zero-length symlink: also rejected earlier by `xfs_dinode_verify` unless `di_nlink == 0` (:654).
- A local symlink with `di_size > fork_size` is rejected by `xfs_dinode_verify_fork` (:427) before `xfs_iformat_local`.

## check: extents fork load (xfs_iformat_extents)
- linux:fs/xfs/libxfs/xfs_inode_fork.c:108. `nex = di_nextents` (data or attr counter), `size = nex * 16`. `size > XFS_DFORK_SIZE` -> warn "corrupt inode ... ((a)extents" + -EFSCORRUPTED (:127-135).
- For each of `nex` records: `xfs_bmbt_disk_get_all` decode (xfs_bmap_btree.c:78): `l0` bit 63 = unwritten flag; startoff = bits 62..9 of l0 (54 bits); startblock = (l0 bits 8..0 << 43) | (l1 >> 21) (52 bits); blockcount = l1 low 21 bits. Then `xfs_bmap_validate_extent` (xfs_bmap.c:6127; see next check); a failing record -> -EFSCORRUPTED with warn "Bmap BTree record corruption in inode ... fork detected" (`xfs_bmap_complain_bad_rec` xfs_bmap.c:1093) and mark sick CORE.
- Not checked at load: records sorted by startoff, overlapping extents, record count against `di_nblocks` precisely (only `nextents + naextents <= nblocks`, inode_buf.c:674), extents crossing each other, cross-linked blocks (these are checker-only: `unobserved` in the kernel reader).
- The extent map is in memory ordered by insertion (`xfs_iext_insert` appended in disk order after `xfs_iext_first`); unsorted records are not rejected by this loader (`xfs_iext_insert` at the cursor; behaviour on disorder `unobserved`).
- Zero records with `di_size > 0` is fine: a file reading as one hole (no check ties size to extents).

## check: extent record validation (xfs_bmap_validate_extent_raw)
- linux:fs/xfs/libxfs/xfs_bmap.c:6085, used by `xfs_iformat_extents` (inode_fork.c:148) and `xfs_iread_bmbt_block` (xfs_bmap.c:1158). Fails (all -> -EFSCORRUPTED, warn with startoff/startblock/blockcount/state):
  1. `xfs_verify_fileext(startoff, blockcount)` (xfs_types.c:244): `off + len <= off` (blockcount 0, or wrap) or `off > XFS_MAX_FILEOFF` or last block > XFS_MAX_FILEOFF. blockcount 0 therefore fails (the record bit-field allows it).
  2. data fork of a realtime file (`XFS_IS_REALTIME_INODE`): `xfs_verify_rtbext` (xfs_types.c:171): wrap, either end block not a valid rt block (`xfs_verify_rtbno`), or with rtgroups crossing an rtgroup. Otherwise `xfs_verify_fsbext` (xfs_types.c:60): wrap, first or last block fails `xfs_verify_fsbno` (outside the filesystem, a bad AG, or an agbno beyond the AG; static AG metadata is `unobserved` inside `xfs_verify_fsbno`), or first and last block in different AGs (AG crossing).
  3. state != NORM and `whichfork != XFS_DATA_FORK` -> fail: unwritten flag in the attr fork is corrupt.
- Delalloc startblock values (high range of the 52-bit space) fall outside `xfs_verify_fsbno` and so fail rule 2 (exact delalloc range is `unobserved`).
- A realtime file's startblock is an rt block number (not an fsblock number) only if the inode has `XFS_DIFLAG_REALTIME`; the same bits on a non-rt inode are read as fsblocks.
- The 54-bit startoff and 52-bit startblock maxima: startoff is always <= XFS_MAX_FILEOFF check (`unobserved` value of XFS_MAX_FILEOFF: xfs_types.h not read); max blockcount `XFS_MAX_BMBT_EXTLEN` = 2^21-1 (xfs_format.h:1869). Extents of longer ranges are two records (writer behaviour).

## check: btree fork root (xfs_iformat_btree)
- linux:fs/xfs/libxfs/xfs_inode_fork.c:175. Reads the `xfs_bmdr_block` at the fork start (`bb_level` be16 at 0, `bb_numrecs` be16 at 2, keys then pointers; pointer array placed at `xfs_bmdr_maxrecs(forksize, 0)` slots: xfs_bmap_btree.c:783). Fails -> warn "corrupt inode ... (btree)" and -EFSCORRUPTED (:201-213) when any of:
  - `if_nextents <= XFS_IFORK_MAXEXT(ip, whichfork)` (the extents would have fit the literal area as an extents fork; xfs_inode_fork.h:79): so a btree-format fork that could be extents is refused. This is checked against the inode's present fork size (`di_forkoff`) and extent count, not the max-by-geometry. So stub XFS-BMAP-021 (btree fork whose records would fit as extents, left after truncation) is REFUSED by this reader: `unobserved` whether the macro uses the current fork size (read: it gives the maximum extents for the fork size, so a btree fork with `di_nextents <= fork_size/16` fails).
  - `nrecs == 0`
  - `xfs_bmdr_space_calc(nrecs) > XFS_DFORK_SIZE` (root block bigger than the fork)
  - `if_nextents > i_nblocks` (more extents than blocks)
  - `level == 0` or `level > XFS_BM_MAXLEVELS(mp, whichfork)` (`xfs_bmap_compute_maxlevels`, xfs_bmap.c:56; value depends on block size and extent counter width).
- On success it builds the in-memory root `xfs_bmdr_to_bmbt` (xfs_bmap_btree.c:~50); no pointer is verified at this point (blocks are read lazily).
- Attr fork: the same function; failure zaps the attr fork and fails the inode (see read path).
- Block reads happen on first extent access (`xfs_iread_extents`, xfs_bmap.c:1181), so a bad bmbt block is found on the first read, stat of size does not need it, `lseek`/read/`FIEMAP` and unlink do.

## check: bmbt block read verifier (xfs_bmbt_read_verify)
- linux:fs/xfs/libxfs/xfs_bmap_btree.c:430 `xfs_bmbt_read_verify`: first `xfs_btree_fsblock_verify_crc` (xfs_btree.c:420): for v5 the CRC32C of the block (crc at offset 64 of the block header) -> -EFSBADCRC on mismatch (v4 has no CRC: skipped). Then `xfs_bmbt_verify` (:395) -> -EFSCORRUPTED if:
  1. magic not `BMAP` (v4) / `BMA3` (v5): `xfs_verify_magic` picks by `xfs_has_crc` (:403); a v5 magic on a v4 filesystem fails.
  2. v5 only: `xfs_btree_fsblock_v5hdr_verify(owner = XFS_RMAP_OWN_UNKNOWN)` (xfs_btree.c:4830): `bb_uuid != sb_meta_uuid`, `bb_blkno != buffer daddr` fail. The owner is NOT compared (passing OWN_UNKNOWN skips the owner check: a wrong `bb_owner` is silent here); the code comment says "just make sure there has been one set" but no zero test exists.
  3. `bb_level > max(m_bm_maxlevels[0], m_bm_maxlevels[1])` -> fail.
  4. `xfs_btree_fsblock_verify(bp, m_bmap_dmxr[level != 0])` (:4851): `bb_numrecs > maxrecs` (leaf maxrecs for level 0, interior otherwise: `xfs_bmbt_maxrecs` xfs_bmap_btree.c:748: (blocksize - header len) / 16 for leaves; / 16 for key+ptr pairs at interior; header 24 bytes v4, 72 bytes v5); `bb_leftsib` or `bb_rightsib` not NULLFSBLOCK and equal to the block's own fsblock, or not a valid fsblock (`xfs_verify_fsbno`) -> fail.
- Outcome: the buffer read fails with EFSBADCRC or EFSCORRUPTED; `xfs_iread_extents` marks the fork sick (`xfs_bmap_mark_sick`, xfs_bmap.c:1220-1222) and the file operation that needed the extents returns that error (EUCLEAN; EFSBADCRC is the same value as EUCLEAN: `unobserved`). The inode stays loaded; other files work.
- Non-verifier cursor checks: while walking, `__xfs_btree_check_fsblock` (xfs_btree.c:159) re-checks uuid, blkno, pad == 0 (v5 `bb_pad`), magic, `bb_level == expected level` (a block whose level does not match its parent -> fail), and numrecs <= maxrecs (including the in-inode root maxrecs for the root); sibling checks via `xfs_btree_check_fsblock_siblings` (xfs_btree.c:68). `xfs_btree_visit_blocks` (used by `xfs_iread_extents`) is the walker: whether it runs `xfs_btree_check_block` on each block is `unobserved` here (visit function not read).
- Not checked by the reader: that the parent key equals the child's first startoff; that sibling pointers are mutually consistent (left of right is self); that block owner matches the inode (v5 `bb_owner`); that records are sorted. These are checker-only (xfs_repair) or silent.

## check: reading all extents of a btree fork (xfs_iread_extents)
- linux:fs/xfs/libxfs/xfs_bmap.c:1181. Visits all blocks (`xfs_btree_visit_blocks`, records at level 0). Per leaf: `ir->loaded + num_recs > if_nextents` -> warn "corrupt dinode ... (btree extents)" + -EFSCORRUPTED (:1142-1149). Each record decodes and runs `xfs_bmap_validate_extent` (:1158) as in the extents fork -> -EFSCORRUPTED with the bad-record warning. After the walk `loaded != if_nextents` -> -EFSCORRUPTED (:1206) (the number of records found must equal `di_nextents`: too few in the leaves is also an error).
- On error the in-memory extent tree is destroyed and the fork is marked sick; the error returns to the caller (read, lseek, fiemap, truncate, readlink of a remote symlink).
- Records need not be mergeable: adjacent normal and unwritten extents, holes anywhere, an all-hole file, extents in any AG, leaves chained by siblings: all load normally if they pass the record checks.
- Sort order and non-overlap across leaves are not tested at load (insertion into the iext tree: `xfs_iext_insert`; behaviour on disorder `unobserved`).

## check: attr fork format (xfs_iformat_attr_fork)
- linux:fs/xfs/libxfs/xfs_inode_fork.c:335. `if_format = di_aformat`; LOCAL -> `xfs_iformat_local` with the shortform `totsize` and `xfs_ifork_verify_local_attr`; EXTENTS and BTREE as above (attr extent count 32 or 16 bits small / 32 bits large, `xfs_dfork_attr_extents`); any other aformat -> -EFSCORRUPTED. On error the attr fork is zapped and the error returned, so the inode fails to load.
- Pre-checks in `xfs_dinode_verify`: with `di_forkoff == 0`, aformat must be 0 or EXTENTS and attr extent count 0 (:727-735); with `di_forkoff != 0`, `xfs_dinode_verify_fork(ATTR_FORK)` (the same format/size rules as the data fork, without the size-vs-format rules that are data-only).
- Extents-format attr fork: records follow `di_forkoff*8` in the literal area, count `di_anextents`; the unwritten flag in an attr record fails validation (see record check).

## check: remote symlink block verifier (xfs_symlink_buf_ops)
- linux:fs/xfs/libxfs/xfs_symlink_remote.c:116 `xfs_symlink_read_verify`: v4 (`!xfs_has_crc`): no verification at all (v4 remote symlink blocks are raw text; any bytes accepted). v5: CRC32C of the block at `XFS_SYMLINK_CRC_OFF` (offset 12) -> -EFSBADCRC; then `xfs_symlink_verify` (:89) -> -EFSCORRUPTED if: magic != `XSLM` (0x58534c4d); `sl_uuid != sb_meta_uuid`; `sl_blkno != buffer daddr`; `sl_offset + sl_bytes >= XFS_SYMLINK_MAXLEN` (1024); `sl_owner == 0`; `!xfs_log_check_lsn(mp, sl_lsn)` (sl_lsn ahead of the log's current lsn -> fail, :110).
- The header (xfs_format.h ~:1505) is 56 bytes: sl_magic 0, sl_offset 4, sl_bytes 8, sl_crc 12, sl_uuid 16, sl_owner 32, sl_blkno 40, sl_lsn 48 (offsets from the stub anchors; struct read not repeated here).
- Header vs position is checked in `xfs_symlink_remote_read` via `xfs_symlink_hdr_ok` (:69): `sl_offset` must equal the running offset, `sl_bytes` must equal the expected byte count for the block (= min(block space, remaining pathlen)), `sl_owner` must equal the inode number; mismatch -> -EFSCORRUPTED with alert "symlink header does not match required off/len/owner" and sick SYMLINK (:279-288). So a wrong `sl_owner` (non-zero) is caught here, not in the verifier.

## check: readlink and remote symlink read (xfs_readlink)
- linux:fs/xfs/xfs_symlink.c:32 xfs_readlink: shutdown -> -EIO; data fork zapped (`xfs_ifork_zapped`) -> -EIO; `pathlen = i_disk_size`; 0 -> -EFSCORRUPTED (:50, sick SYMLINK); `> XFS_SYMLINK_MAXLEN` -> alert and -EFSCORRUPTED (:53); LOCAL format with null `if_data` -> -EFSCORRUPTED; LOCAL -> memcpy of `pathlen + 1` (NUL-terminated); otherwise `xfs_symlink_remote_read` (symlink_remote.c:239).
- `xfs_symlink_remote_read`: `fsblocks = xfs_symlink_blocks(pathlen)` = ceil(pathlen / (blocksize - 56 on v5, blocksize on v4)) (symlink_remote.c:29; `XFS_SYMLINK_BUF_SPACE` xfs_format.h:1529); `xfs_bmapi_read(0, fsblocks, mval[3])` (max 3 maps, XFS_SYMLINK_MAPS). For each returned mapping the whole extent is read as one buffer with `xfs_symlink_buf_ops`, so one extent of several blocks is one buffer with one header (the header is per extent, not per fs block, on this read path; v5 writer makes `sl_offset` per extent likewise: `xfs_symlink_write_target` symlink_remote.c:356-381). A symlink needing more than 3 maps cannot be read in full (only `nmaps` returned; trailing text then missing; the `ASSERT(pathlen == 0)` compiles out: `unobserved` outcome, likely a short or unterminated link).
- Holes: a hole in the map or fewer blocks than `xfs_symlink_blocks` returns fewer or non-real maps; `xfs_bmapi_read` returns hole/delalloc mappings with `br_startblock` HOLESTARTBLOCK, and the code reads them as buffers at a bogus address: outcome `unobserved` (not traced: `xfs_bmapi_read` not read).
- Remote symlinks with a non-contiguous layout (two extents, nextents 2) are accepted: each mapping is a separate buffer with its own v5 header, offsets accumulate.
- Reader result for a `di_size` over the fork on the LOCAL path is already refused at load (xfs_inode_buf.c:427).

## check: symlink creation limits (xfs_symlink, for builds)
- linux:fs/xfs/xfs_symlink.c:84. `pathlen = strlen(target)`; `pathlen >= XFS_SYMLINK_MAXLEN` (1024) -> -ENAMETOOLONG (:124): the kernel cannot create a 1024-byte symlink; 1023 is the longest it makes. A 1024-byte target needs a field edit (the reader accepts `di_size == 1024`: readlink :53 uses `>`; the verifier `xfs_symlink_verify` needs `sl_offset + sl_bytes < 1024`, so a single 1024-byte v5 block fails with offset 0 + bytes 1024 >= 1024; v4 has no such check). This affects stubs the form "Longest symlink target, 1023 bytes, in one block" and XFS-GRD-SYMLINK-011: reader outcome for `di_size` 1024 is: v4 reads; v5 remote read fails with EUCLEAN (`sl_bytes` would be 1024; verifier :105).
- Local vs remote: `pathlen <= XFS_LITINO(mp) && !xfs_has_parent(mp)` -> `fs_blocks = 0` (:139) and `xfs_symlink_write_target` stores it inline when `pathlen <= xfs_inode_data_fork_size(ip)` (symlink_remote.c:336, in-memory fork size, after the attr fork offset is set); else `fs_blocks = xfs_symlink_blocks`; with parent pointers the target is always remote-sized check (`unobserved` end state: depends on `xfs_inode_data_fork_size`).
- Local limit: v5 inode 512 bytes: literal 336 bytes (512 - 176); v4 (v2 inode, 512 bytes): 412 (512 - 100); with an attr fork `di_forkoff*8` bytes only. Inode size and forkoff vary: the exact numbers follow `XFS_LITINO` (xfs_format.h:1093).
- Remote symlink on v5: block = 56-byte header + text; 512-byte block gives 456 text bytes, 4096-byte block 4040; on v4 raw text from byte 0 (`xfs_symlink_local_to_remote` :169 writes raw `memcpy` when `!xfs_has_crc`).
- A local symlink (inode text) turned remote by `xfs_symlink_local_to_remote` is a conversion done when an attr fork is added and the data fork must be moved (writer side, `xfs_bmap_add_attrfork_local`, xfs_bmap.c:960); not a reader path.

## check: symlink zapped (online repair state)
- `XFS_SICK_INO_SYMLINK_ZAPPED` is an in-core health flag, not on disk: scrub repair rewrites the target to a one-byte placeholder (linux:fs/xfs/scrub/symlink_repair.c:183; sick bit linux:fs/xfs/xfs_health.c:626). The reader sees an ordinary symlink with `di_size` 1; a case built by field edit shows no difference on disk. `xfs_readlink` returns EIO only when `xfs_ifork_zapped` (in-memory flag, `unobserved` how it is set from disk: it is not).

## check: v1 inodes and old forms (IRIX era)
- `di_version == 1` is accepted by `xfs_dinode_good_version` for non-v5 filesystems (read path `xfs_inode_from_disk` converts v1 to v2 in memory: `set_nlink(di_metatype)` as `di_onlink`, `i_projid = 0`, xfs_inode_buf.c:213-216) and v1 inodes skip all v3 checks. `unobserved` whether the v7.3 mount refuses v1 inodes without the IRIX flag at mount; whether `xfs_dinode_good_version` accepts 1 (function not read).
- The unwritten flag as an IRIX-era different bit: the v7.3 reader always interprets bit 63 of l0 as the unwritten flag (xfs_bmap_btree.c:88), even if the superblock says no unwritten extents (there is no feature gate on the read path: `unobserved` if mount sb checks forbid it).

## check: nextents, nrext64 counters
- linux:fs/xfs/libxfs/xfs_inode_buf.c:513 xfs_dinode_verify_nrext64: `XFS_DIFLAG2_NREXT64` on an inode without the superblock `NREXT64` incompat bit, or with `di_nrext64_pad != 0`, -> fail (EUCLEAN at inode load). With the flag off, a v3 inode must have `di_v3_pad == 0`.
- With the flag, the data fork count is a 64-bit field at core offset 24 (`di_big_nextents`) and the attr count a 32-bit field at 32 (`di_nextents` field offset 76 for the small counter; the large-form offsets: `unobserved` here, see xfs_dfork_nextents in xfs_inode_buf.h not read). Maximums: xfs_format.h:1062-1065.
- Extents count in extents format is `di_nextents` itself: a count that disagrees with the number of valid records is read as that many records (no terminator), see check: extents fork load.

## check: file size against extents and blocks
- No check ties `di_size` to the extent map for regular files: a trailing hole, an all-hole file with size > 0, size 0 with preallocated blocks, and blocks beyond EOF all load. `xfs_dinode_verify` only requires `nextents + naextents <= nblocks` (:674) and, v3, that `nextents + naextents == 0` implies `nblocks == 0` unless META_BTREE (:789).
- `di_nblocks` is not checked against the actual mapped block count by the reader (checker only).
- Realtime file: needs `XFS_DIFLAG_REALTIME` and an rt device at mount, else EUCLEAN at inode load (:685).

## check: inode mode and permission bits
- File-type check only (xfs_inode_buf.c:646). Setuid/setgid/sticky (07000) and permission bits are free on all file types; on metadir inodes `mode & 0777` must be 0 (:563).
- `mode & S_IFMT == 0` with `mode != 0` cannot happen; `mode == 0` is the uninitialized-inode form: accepted, not instantiated.

## check: large and zero di_nlink on a special file
- No check on `di_nlink` for special files; only symlink/dir with size 0 care (xfs_inode_buf.c:654). `di_nlink` is 32-bit on v2/v3 (`set_nlink(be32)`, :218); v1 uses the 16-bit `di_onlink` (:215). A zero link count on a mounted fs is read normally (the inode is orphan processing material for unlinked recovery, `unobserved` outside this unit).

## check: metadir file-format flags (summary)
- META_BTREE (di_format 5) is accepted only with metadir, the `XFS_DIFLAG2_METADATA` flag and a metatype of RTRMAP or RTREFCOUNT (xfs_inode_buf.c:453-476). Other metadir inodes are ordinary extents/btree format. Metadir inodes: mode only regular or dir, `mode & 0777 == 0`, uid and gid 0, mandatory flags (:535-591). Belongs to reader-kernel-metadir if it exists; listed here because the stubs (XFS-INV-BMAP-008) cite the format check.

## unobserved index
- Hole, unwritten and delalloc read behaviour (`xfs_bmapi_read`, iomap): not read.
- Behaviour of `xfs_iext_insert` on unsorted or overlapping records.
- `xfs_verify_fsbno` internals (which static AG metadata blocks are refused).
- Whether `xfs_btree_visit_blocks` applies `xfs_btree_check_block` per block.
- User-space errno for EFSBADCRC and EFSCORRUPTED (both -EUCLEAN per the usual definition; `xfs_linux.h` not read).
- Large-extent-counter field offsets and `xfs_dfork_nextents`.
- Remote symlink with more than 3 extents or a hole in its map.
- Pre-v7.3 kernels (older eras) for every claim above.
