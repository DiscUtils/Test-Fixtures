# Trace: xfs_repair as checker of file forks and symlinks (xfsprogs-dev v7.3.0)

Source: `xfsprogs-dev:repair/`. Pointer form `file:line symbol`. "-n" = `no_modify` set; "default" = repair mode (`!no_modify`). All messages go through `do_warn` (the run goes on) unless said. The exit status is `unobserved` here (rules section 3 maps it). Reader = this checker only; the kernel's fork readers are in reader-kernel-file.

## flow: where forks and symlinks are checked
- `dinode.c:3018 process_dinode_int` runs per inode in phase 3 (`check_dups=0`, `ino_discovery=1`) and again in phase 4 (`check_dups=1`). Order for a live inode: mode/format (`dinode.c:3245`), then `process_check_inode_sizes` (`dinode.c:3605`), `process_check_inode_forkoff` (`dinode.c:3611`), `process_inode_data_fork` (`dinode.c:3632`), `process_inode_attr_fork` (`dinode.c:3642`), special-file nblocks (`dinode.c:3654-3665`), `process_inode_blocks_and_extents` (`dinode.c:3673`), then type checks: directory, `process_symlink` (`dinode.c:3691`), quota.
- `clear_bad_out` (`dinode.c:3734`): default calls `clear_dinode` (inode becomes free, mode 0 / unused) and the later directory scan junks the entries pointing to it; -n clears nothing and only marks the inode unused in the incore state (`*used = is_free`). `bad_out` (`dinode.c:3739`) does the same incore marking without `clear_dinode` (data fork errors already cleared it inside `process_inode_data_fork`). Every "return 1" check below ends in one of these.
- The data fork has a second pass in phase 4 with `check_dups=1` (`dinode.c:2538-2588`); the first pass sets the incore block map, the second only looks for blocks claimed twice.

## check: inode mode and data fork format disagree
- `dinode.c:1992 check_dinode_mode_format`: `di_format == UUID` (4) is always bad; FIFO/CHR/BLK/SOCK need `DEV`; DIR needs LOCAL..BTREE; REG needs EXTENTS or BTREE (or META_BTREE with metatype RTRMAP/RTREFCOUNT); LNK needs LOCAL or EXTENTS (`dinode.c:2025-2027`); an invalid mode returns 0 here (checked elsewhere). `di_mode == 0` skips the check.
- On failure (`dinode.c:3245-3251`): `bad inode format in inode %llu` (not printed for an uncertain inode), then `clear_bad_out`. default: cleared. -n: reported, nothing changed.

## check: symlink size versus format and extent list
- `dinode.c:2148 process_check_inode_sizes`, type `XR_INO_SYMLINK` (`dinode.c:2174`) calls `process_symlink_extlist` (`dinode.c:1594`); a nonzero return prints `bad data fork in symlink %llu` and clears the inode.
- `di_size <= XFS_DFORK_DSIZE` (fits the literal area): format LOCAL or EXTENTS passes. Anything else (BTREE) prints `mismatch between format (%d) and size (%lld) in symlink ino %llu` (`dinode.c:1606-1614`).
- `di_size` larger than the literal area with format LOCAL prints `mismatch between format (%d) and size (%lld) in symlink inode %llu` (`dinode.c:1616-1621`). (A btree-format fork with a large size passes this check and is caught by the extent count check below.)
- Extent count `di_nextents > max_symlink_blocks` prints `bad number of extents (%llu) in symlink %llu data fork` (`dinode.c:1631`). `max_symlink_blocks = libxfs_symlink_blocks(mp, XFS_SYMLINK_MAXLEN)` (`xfs_repair.c:1194`): 1024 bytes over the block-sized, header-adjusted payload (v5: each block loses a 56-byte `xfs_dsymlink_hdr`; v4: raw, so 2 blocks at 512 B, 1 at 1 KiB and up). The count is read as raw records from the literal area, so a btree-format fork is read as if it were an extent list.
- Each record in order (`dinode.c:1641-1658`): `startoff` must equal the running offset (starts 0, so a hole fails): `bad extent #%llu offset (%llu) in symlink %llu data fork`; `blockcount == 0` or larger than the blocks still allowed: `bad extent #%llu count (%llu) in symlink %llu data fork`. The sum of counts is therefore capped at `max_symlink_blocks`.
- default: inode cleared. -n: reported only.

## check: symlink too long, zero size, remote blocks, NUL byte
- `dinode.c:1909 process_symlink`, run after the forks are accepted. `di_size >= XFS_SYMLINK_MAXLEN` (1024, so 1024 itself fails; `XFS_SYMLINK_MAXLEN` is 1024 and the limit here is exclusive) prints `symlink in inode %llu too long (%llu chars)` (`dinode.c:1924`). `di_size == 0` prints `zero size symlink in inode %llu` (`dinode.c:1930`). Both return 1. Note: repair rejects a 1024-byte target that the kernel's create path allows (`dinode.c:1924` is `>=`); the kernel limit is in reader-kernel-file.
- LOCAL: the target is copied from the fork (`dinode.c:1940-1946`); `process_lclinode` earlier requires `di_size <= XFS_DFORK_DSIZE` (`dinode.c:1564`, see next check).
- Remote: `process_symlink_remote` (`dinode.c:1803`) walks the data fork block map (the block map is built for symlinks because `type != XR_INO_DATA`, `dinode.c:2456`). Per contiguous run of blocks:
  - `blkmap_get` gives NULL (hole or too few blocks): `cannot read inode %llu, file block %d, NULL disk block` (`dinode.c:1827-1833`).
  - read fails: `cannot read inode %llu, file block %d, disk block %llu` (`dinode.c:1852`).
  - v5 buffer verifier says corrupt (`xfs_symlink_buf_ops`: magic, blkno, uuid, owner, bad structure): `Corrupt symlink remote block %llu, inode %llu.` (`dinode.c:1858`). The read uses `LIBXFS_READBUF_SALVAGE`, so a failed verifier does not abort the read.
  - bad CRC (`-EFSBADCRC`): `Bad symlink buffer CRC, block %llu, inode %llu.` then `Correcting CRC, but symlink may be bad.` and continues; default marks the buffer dirty so it is rewritten with a good CRC, -n leaves it (`dinode.c:1865-1899`).
  - v5 only: `libxfs_symlink_hdr_ok(ino, offset, byte_cnt, bp)` (offset, length and owner of the header against the position in the target) failing prints `bad symlink header ino %llu, file block %d, disk block %llu` (`dinode.c:1876-1884`). v4 has no header and no such check.
  - A remote target that ends before `di_size` bytes are found is caught by the NULL block check above; blocks beyond `di_size` are never read.
- NUL: `null_check` (`dinode.c:1667`) over `di_size` bytes: `found illegal null character in symlink inode %llu` (`dinode.c:1960`). Non-UTF-8 bytes are not checked.
- Any nonzero return gives `problem with symbolic link in inode %llu` (`dinode.c:3691`) and `clear_bad_out`: default clears, -n reports only.

## check: local fork too large (data and attr)
- `dinode.c:1553 process_lclinode`: data fork with `di_size > XFS_DFORK_DSIZE` prints `local inode %llu data fork is too large (size = %lld, max = %zu)` (`dinode.c:1564`) and returns 1. This runs for every LOCAL data fork (directory, symlink). For a symlink the size/format check above reaches it first only when the size fits; see the previous section.
- Attr fork LOCAL: `hdr->totsize > XFS_DFORK_ASIZE` prints `local inode %llu attr fork too large (size %d, max = %zu)`; `totsize < sizeof(xfs_attr_sf_hdr)` prints `local inode %llu attr too small (size = %d, min size = %zd)` (`dinode.c:1571-1587`).
- Data fork error handling: `bad data fork in inode %llu` (`dinode.c:2510`); default clears the inode (`clear_dinode`, `dinode.c:2527`), -n returns 1 and only reports. Attr fork error handling: see `check: attr fork format and errors`.

## check: extent record order, overlap, zero length, unwritten
- `dinode.c:543 process_bmbt_reclist_int` (called for extents-format forks via `process_exinode` `dinode.c:1494`, and for every bmbt leaf via `scan.c:210 scan_bmapbt`). Per record, in order:
  - sorted: `i > 0 && prev_off + prev_count > startoff` prints `bmap rec out of order, inode %llu entry %llu [o s c] [...], %llu [...]` (`dinode.c:591`). Equal (adjacent) is fine; an overlap or a decreasing offset fails. Holes are fine.
  - unwritten (`br_state != NORM`) in the attr fork: `unwritten extent (off = %llu, fsbno = %llu) in ino %llu attr fork` (`dinode.c:606`); in a non-regular (and non-realtime-data) inode: `unwritten extent (...) in non-regular file ino %llu` (`dinode.c:616`). Regular files and realtime files may hold them.
  - `br_blockcount == 0`: `zero length extent (off = %llu, fsbno = %llu) in ino %llu` (`dinode.c:629`).
  - realtime data forks without rtgroups go through `process_rt_rec` (`dinode.c:457`) instead of the checks that follow (see `check: extent record range`).
- All of these `goto done`: the loop stops, `*numrecs` is cut to the index reached with `correcting nextents for inode %llu` (`dinode.c:869`), and the function returns 1 (error = 1 is only cleared at the end of a clean loop). The caller then prints `bad data fork in inode` and clears (see flow); the data fork of a non-clearable inode (attr fork) is handled as in `check: attr fork format and errors`.

## check: extent record range (start, end, AG crossing, max offset)
- `dinode.c:240 verify_dfsbno_range`, called in `process_bmbt_reclist_int` before the block walk for normal extents: start and end (`startblock + blockcount - 1`) in different AGs (or realtime groups): `inode %llu - bad extent overflows - start %llu, end %llu, offset %llu`; start not a valid fsbno (AG number or AG block beyond `sb_agblocks`/`sb_dblocks`, see `libxfs_verify_fsbno`): `inode %llu - bad extent starting block number %llu, offset %llu`; end not valid: `inode %llu - bad extent last block number %llu, offset %llu` (`dinode.c:640-680`). Order of tests: AG crossing, then start, then end. A start inside the last AG's range but past `sb_dblocks` is BADSTART or BADEND by where it falls.
- `startoff + blockcount - 1 > XFS_MAX_FILEOFF` prints `inode %llu - extent exceeds max offset - start %llu, count %llu, physical block %llu` (`dinode.c:686`).
- Realtime blocks on a non-rtgroups fs: `process_rt_rec` (`dinode.c:457`), with `process_rt_rec_state` / `process_rt_rec_dups` (`dinode.c:301`, `dinode.c:273`) checking each realtime extent against the rt bitmap state; the exact messages are `unobserved` here (not read).
- Each failure is `goto done`, same result as the previous check (inode cleared in default; -n reports).
- The delalloc range (startblock past the valid fsbno range) is just BADSTART; the code has no delalloc-specific check.

## check: extent claims blocks used elsewhere (cross-link, free, metadata)
- Per block range, `get_bmap_ext` state (`dinode.c:749-795`, phase 3 with `check_dups=0`):
  - `XR_E_FREE` (non-realtime) or `FREE1`: `%s fork in ino %llu claims free block %llu` (only a warning, the scan continues and the block is then set in use).
  - `XR_E_FS_MAP`, `INO`, `INUSE_FS`, `REFC` (AG headers, btrees, inode chunks, refcount): `%s fork in inode %llu claims metadata block %llu` and `goto done` (error). `FS_MAP1`, `INO1`, `INUSE_FS1` (rmap view) first print `rmap claims metadata use!`; `XR_E_METADATA` (metadata-directory file block): `%s fork in inode %llu claims metadata file block %llu`, a warning only.
  - `XR_E_INUSE` or `MULT` (already claimed by another file): `%s fork in %s inode %llu claims used block %llu` and error; on a reflink fs for a normal extent in a reflink-capable file type it is allowed, an unwritten one prints `... claims shared unwritten block %llu` and errors (`dinode.c:784-789`).
  - `XR_E_COW`: `%s fork in %s inode %llu claims CoW block %llu` and error.
  - `XR_E_BAD_STATE` / default: `do_error` (fatal, repair exits).
- The pass with `check_dups=1` (`dinode.c:2538`) uses `scan_bmbt_reclist` (`dinode.c:904`) for the same range and block-state checks, so the second claimant of a shared block is the one named in the message in phase 3 and the first only in the dup pass. After clean extents the blocks are set `XR_E_INUSE` or `XR_E_MULT` (`the loop after the dup check`); `*tot` is the sum of counts.
- Duplicate-block resolution is phase 4's dup pass: `unobserved` here beyond the messages above.

## check: bmbt root in the inode (level, numrecs, space)
- `dinode.c:1318 process_btinode` (data fork and attr fork with BTREE format). Reads `xfs_bmdr_block` at the fork start: `bb_level == 0` or `> XFS_BM_MAXLEVELS(mp, whichfork)`: `bad level %d in inode %llu bmap btree root block` (`dinode.c:1356`). `bb_numrecs == 0`: `bad numrecs 0 in inode %llu bmap btree root block` (`dinode.c:1370`). `xfs_bmdr_space_calc(numrecs) > XFS_DFORK_SIZE`: `indicated size of %s btree root (%zu bytes) greater than space in inode %llu %s fork` (`dinode.c:1379`). All return 1.
- Pointer array position is from `libxfs_bmdr_maxrecs(XFS_DFORK_SIZE, 0)` (`dinode.c:1389`), so a wrong `di_forkoff` moves where pointers are read. Each root pointer: `!libxfs_verify_fsbno` prints `bad bmap btree ptr 0x%llx in ino %llu` (`dinode.c:1400`), return 1.
- Root key versus child first key (phase 3 only, `!check_dups`, `dinode.c:1418`): default `correcting key in bmbt root (was %llu, now %llu) in inode %llu %s fork` and the key in the inode is rewritten (`*dirty`); -n `bad key in bmbt root (is %llu, would reset to %llu) in inode %llu %s fork`. Not an inode-clearing error.
- Root keys not strictly ascending: `out of order bmbt root key %llu in inode %llu %s fork` (`dinode.c:1449`), return 1.
- After all children: counted extents `*nex <= XFS_DFORK_SIZE / sizeof(bmbt_rec)` (would fit in extents format): `extent count for ino %llu %s fork too low (%llu) for file format` (`dinode.c:1464`), return 1. This means a btree-format fork that should have been extents (truncated file) is cleared (default) or reported (-n), not converted.
- Last leaf's `bb_rightsib != NULLFSBLOCK`: `bad fwd (right) sibling pointer (saw %llu should be NULLFSBLOCK)` and `in inode %llu (%s fork) bmap btree block %llu` (`dinode.c:1475-1484`), return 1.
- The magic used for children is `XFS_BMAP_CRC_MAGIC` on v5 and `XFS_BMAP_MAGIC` on v4 (`dinode.c:1350`).

## check: bmbt block header (magic, level, owner, blkno, uuid, crc)
- `scan.c:127 scan_lbtree` reads each block with `xfs_bmbt_buf_ops` and the salvage reader. A verifier failure (`EFSBADCRC` or `EFSCORRUPTED`) prints `btree block %d/%d is suspect, error %d` and bumps `suspect` (`scan.c:171-178`); for bad CRC it prints this a second time and, in default, marks the block dirty so it is rewritten (`scan.c:184-199`). A read that fails outright is `do_error` `can't read btree block %d/%d` (fatal, `scan.c:168`).
- `scan.c:210 scan_bmapbt` then checks, each returning 1 (inode cleared in default): `bb_magic != magic`: `bad magic # %#x in inode %llu (%s fork) bmbt block %llu` (`scan.c:251`); `bb_level != expected`: `expected level %d got %d in inode %llu, (%s fork) bmbt block %llu` (`scan.c:257`). v5 only: `bb_owner != ino`: `expected owner inode %llu, got %llu, bmbt block %llu`; `bb_blkno != daddr`: `expected block %llu, got %llu, bmbt block %llu`; uuid != `sb_meta_uuid`: `wrong FS UUID, bmbt block %llu` (`scan.c:267-287`).
- A suspect block (bad CRC or verifier error only) makes the function end with `return suspect > 0 ? 1 : 0` (`scan.c:586`), so such a block fails the tree even if the field checks pass. The comment (`scan.c:221-227`) states that, unlike the AG btrees, any bmbt problem bails and the inode is cleared.
- v4 blocks have no CRC, owner, blkno or uuid; only magic, level and the structural checks run.

## check: bmbt sibling pointers and keys
- Phase 3 only (`check_dups == 0`), `scan.c:300-340`. The cursor remembers, per level, the previous block and its right sibling. A block that is not the first at its level: `bno != right_fsbno of the previous` gives `bad fwd (right) sibling pointer (saw %llu parent block says %llu)` and `in inode %llu (%s fork) bmap btree block %llu`; `bb_leftsib != previous fsbno` gives `bad back (left) sibling pointer (saw %llu parent block says %llu)` + same second line. First block at a level with `bb_leftsib != NULLFSBLOCK`: `bad back (left) sibling pointer (saw %llu should be NULL (0))` + second line. All return 1.
- Last interior block at a level whose last child has a non-NULL right sibling: `bad fwd (right) sibling pointer (saw %llu should be NULLFSBLOCK)` (`scan.c:569`), return 1.
- Interior key versus child's first key (`scan.c:535`): default `correcting bt key (was %llu, now %llu) in inode %llu` with `%s fork, btree block %llu` and the key is fixed in the block; -n `bad btree key (is %llu, should be %llu) in inode %llu` + same second line. Not an error return.
- Interior pointer not a valid fsbno: `bad bmap btree ptr 0x%llx in ino %llu` (`scan.c:509`), return 1.
- Leaf out of key order between leaves: `first_key <= previous leaf's last_key` prints `out-of-order bmap key (file offset) in inode %llu, %s fork, fsbno %llu` (`scan.c:473`), return 1.
- The sibling checks are not in v5-only code; they run on v4 too.

## check: bmbt block record counts (min and max per block)
- Leaf: `numrecs > m_bmap_dmxr[0]` or (non-root and `numrecs < m_bmap_dmnr[0]`): `inode %llu bad # of bmap records (%llu, min - %u, max - %u)` (`scan.c:442`), return 1. Interior: same with `m_bmap_dmxr[1]`, `m_bmap_dmnr[1]` (`scan.c:491-497`). The minimum is half the maximum (`dmnr`); the root (called with `isroot=1` from `process_btinode`) is exempt from the minimum. A full block (`numrecs == maxrecs`) passes; the value of `m_bmap_dmnr` per block size is computed in libxfs and `unobserved` here.
- Leaf records are checked by `process_bmbt_reclist` (see the extent checks above), with the `*nex` total taken from `numrecs` per leaf before the loop (`scan.c:455`).
- The sum of records in the leaves is `nex`; it is later compared with `di_nextents` (see `check: nblocks and extent counters`).

## check: bmbt height (maximum levels)
- Root: `level == 0 || level > XFS_BM_MAXLEVELS(mp, whichfork)` (`dinode.c:1356`, message under `check: bmbt root in the inode`). `init_bm_cursor(&cursor, level + 1)` sizes the per-level cursor (`dinode.c:1387`). The interior block level is compared with `level` descending from the root (`scan.c:257`); a block whose level differs fails as in the header check. The maximum for the geometry is computed in libxfs (`xfs_bmap_compute_maxlevels`), `unobserved` here.

## check: attr fork format and errors
- `dinode.c:2596 process_inode_attr_fork`: no attr fork (`di_forkoff == 0`) and `di_aformat != EXTENTS`: `bad attribute format %d in inode %llu, ` then default `resetting value` (sets `di_aformat = EXTENTS`, dirty) or -n `would reset value` (`dinode.c:2620-2632`). With an attr fork the format switches (`dinode.c:2644-2672`): LOCAL goes to `process_lclinode`; EXTENTS and BTREE go to `process_exinode` and `process_btinode` with an attr block map; any other value prints `illegal attribute format %d, ino %llu` and counts as an error.
- Attr fork error (`dinode.c:2675-2711`): `bad attribute fork in inode %llu`. Default: first it tries `rebuild_bmap` from rmap data for extents/btree (`rebuilding inode %llu attr fork`; on success it retries; on failure `inode %llu attr fork rebuild failed, error %d`), then `, clearing attr fork` (the attr fork is emptied, the inode lives on, return 0). -n: `would have tried to rebuild inode %llu attr fork or cleared it` or `, would clear attr fork`. The unwritten-extent-in-attr-fork and other `process_bmbt_reclist` errors come here.
- `process_attributes` content problems (attr blocks) are another unit's trace (`unobserved` here).
- The data fork version of the same flow (`dinode.c:2509-2535`): rebuild attempt only when rmapbt is trusted (`!rmapbt_suspect`), for extents or btree format; messages `rebuilding inode %llu data fork`, `inode %llu data fork rebuild failed, error %d, clearing`, -n `would have tried to rebuild inode %llu data fork`. `rebuild_bmap` is in `repair/bmap_repair.c`, not traced (`unobserved`); it needs a usable reverse-map btree.

## check: attr fork offset (di_forkoff)
- `dinode.c:2269 process_check_inode_forkoff`, `di_forkoff == 0` passes. DEV format: forkoff must equal `roundup(sizeof(xfs_dev_t), 8) >> 3` (= 1): `bad attr fork offset %d in dev inode %llu, should be %d`. META_BTREE: needs metadir and parent pointers, else `metadata inode %llu type %d cannot have attr fork`. LOCAL, EXTENTS, BTREE: `di_forkoff >= XFS_LITINO(mp) >> 3`: `bad attr fork offset %d in inode %llu, max=%zu` (`dinode.c:2298`). Any other format value: `do_error` `unexpected inode format %d` (fatal) (`dinode.c:2306`).
- Returns 1: `clear_bad_out` (default clears the inode; -n reports only).

## check: nblocks and extent counters
- `dinode.c:2316 process_inode_blocks_and_extents` (phase 3 and 4):
  - `di_nblocks` vs counted blocks (data + attr + bmbt blocks): default `correcting nblocks for inode %llu, was %llu - counted %llu` (field rewritten); -n `bad nblocks %llu for inode %llu, would reset to %llu`.
  - counted data extents `>` `xfs_iext_max_nextents(large)` for the data fork: `too many data fork extents (%llu) in inode %llu`, return 1 (clear).
  - stored data extent count != counted: default `correcting nextents for inode %llu, was %llu - counted %llu` (writes `di_big_nextents` with NREXT64, else `di_nextents`); -n `bad nextents %llu for inode %llu, would reset to %llu`.
  - attr: `too many attr fork extents (%llu) in inode %llu` (return 1), `correcting anextents for inode ...` / -n `bad anextents %llu for inode %llu, would reset to %llu`.
  - `nblocks < nextents + anextents`: `nblocks (%llu) smaller than nextents for inode %llu`, return 1 (clear) (`dinode.c:2399`).
- A stored `di_nextents` larger than the fork can hold does not stop the walk: the walk uses `xfs_dfork_data_extents` capped at `xfs_iext_max_nextents` and falls back to `*nex` (`dinode.c:1526-1530`, `dinode.c:2438-2448`, where an impossible count or one above `di_nblocks` is replaced by 1 for the block map size only). In extents format the number of records read is the stored `di_nextents` (not the literal area size); a count past the literal area reads into the attr fork area and beyond: `unobserved` (not traced to the byte).
- Special files: after the forks, `totblocks != 0` for CHR/BLK/SOCK/FIFO prints `size of %s inode %llu != 0 (%llu blocks)` and clears (`dinode.c:3659`); `di_size != 0` for those types, and for quota inodes, prints `size of %s inode %llu != 0 (%lld bytes)` (`dinode.c:2192`, in `process_check_inode_sizes`). `di_nextents != 0` for special files: a DEV fork is never read for extents (`dinode.c:2501`), so only `process_inode_blocks_and_extents` can notice it: the stored count differs from the counted 0 and is corrected (default) or reported (-n) as `nextents`.

## check: format and type per fork (symlink btree, dir/reg formats)
- Symlink with BTREE format: passes `check_dinode_mode_format`? No, LNK allows only LOCAL..EXTENTS (`dinode.c:2025`): `bad inode format in inode %llu` and the inode is cleared (default) before any extent walk. So `XFS-INV-SYMLINK-003` first part is caught here.
- Regular file with LOCAL format: `bad inode format in inode` (REG allows only EXTENTS, BTREE).
- Directory with LOCAL, EXTENTS, BTREE passes; size/format agreement is in `process_check_inode_sizes` (`dinode.c:2159`, directory owner trace).
- Unknown `di_format` values (6 and above) for a mode that passes `check_dinode_mode_format` (e.g. invalid mode, `return 0` at `dinode.c:2031`) reach `process_inode_data_fork`'s default: `do_error` `unknown format %d, ino %llu (mode = %d)` (fatal, repair stops; `dinode.c:2505`). Unknown mode types are handled by the mode check in phase 3 (not this unit's code), `unobserved` here.

## unobserved or not traced
- `process_rt_rec` message texts (`dinode.c:457`), realtime rmap and refcount forks (`process_rtrmap`, `process_rtrefc`), quota inodes, `rebuild_bmap` (`bmap_repair.c`), attribute block contents (`process_attributes`), and `libxfs_symlink_hdr_ok` internals (libxfs).
- Exit status for each check: see rules section 3.
- What an older xfs_repair (before v7.3.0) did: `unobserved`; no stub names an older era.
