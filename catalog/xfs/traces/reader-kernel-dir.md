# Trace: reader-kernel-dir (Linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`; "~" = within a few lines. EFSCORRUPTED is -EUCLEAN; EFSBADCRC likewise a distinct code (user-space errno `unobserved`).
No older era was asked for; older forms are `unobserved`.
Switches: CONFIG_XFS_SUPPORT_V4 (v4 mount refused without it), CONFIG_XFS_SUPPORT_ASCII_CI (ascii-ci mount refused with EINVAL without it: linux:fs/xfs/xfs_super.c:1818 xfs_fs_fill_super). CONFIG_XFS_DEBUG is off on the standard host, so the DEBUG-only wrappers `xfs_dir3_data_check` and `xfs_dir3_leaf_check` do nothing; the real checks are the verifiers below.

## read path: overview and dispatch
- Entry points: lookup `xfs_dir_lookup` (linux:fs/xfs/libxfs/xfs_dir2.c:426) -> `xfs_dir_lookup_args` (:392); readdir `xfs_readdir` (linux:fs/xfs/xfs_dir2_readdir.c:511).
- Form is chosen by `xfs_dir2_format` (linux:fs/xfs/libxfs/xfs_dir2.c:265): di_format LOCAL -> shortform; else the last mapped offset (`xfs_bmap_last_offset`): eof == 1 dir block -> BLOCK (and `di_size != blksize` -> -EFSCORRUPTED, dir marked sick); eof == leafblk + fsbcount -> LEAF; otherwise NODE. The form follows the extent map, not any magic.
- `xfs_readdir` returns -EIO if the fs is shut down or the data fork is zapped (xfs_dir2_readdir.c:511 xfs_readdir). LOCAL -> `xfs_dir2_sf_getdents` with no buffer read; BLOCK -> `xfs_dir2_block_getdents`; LEAF and NODE -> `xfs_dir2_leaf_getdents` (the same reader).
- Geometry `xfs_da_mount` (linux:fs/xfs/libxfs/xfs_dir2.c:~108-188): blksize = blocksize << sb_dirblklog; data_entry_offset 64 (v5, dir3 header) or 16 (v4); data_first_offset = entry_offset + entsize(1) + entsize(2); datablk/leafblk/freeblk at 0 / 32GiB / 64GiB. v4 versus v5 headers is chosen by `xfs_has_crc` (the superblock), never per directory.
- ftype present: v4 sb_features2 FTYPE bit (only if versionnum MOREBITSBIT is set) or v5 incompat FTYPE (linux:fs/xfs/libxfs/xfs_sb.c:135-170 xfs_sb_version_to_features). ASCII-CI = versionnum BORGBIT (xfs_sb.c:141).

## check: sb DIRV2BIT (directory version 1)
- v4 `xfs_sb_good_version` (linux:fs/xfs/libxfs/xfs_sb.c:106): `!(sb_versionnum & DIRV2BIT)` returns false -> mount fails (errno `unobserved`). No v1 directory reader exists; `xfs_da_mount` ASSERTs DIRV2BIT (xfs_dir2.c:~104).

## check: sb dirblklog
- `xfs_validate_sb_common` (linux:fs/xfs/libxfs/xfs_sb.c:629): `sb_dirblklog + sb_blocklog > XFS_MAX_BLOCKSIZE_LOG` (16) -> mount fails. Smaller values are accepted and used as is by `xfs_da_mount`.

## check: sb ftype and the features2 duplicate
- `xfs_sb_has_mismatched_features2` (linux:fs/xfs/libxfs/xfs_format.h:314): sb_bad_features2 != sb_features2 -> mount warns "correcting sb_features alignment problem", ORs bad into features2 and sets m_update_sb (linux:fs/xfs/xfs_mount.c:~863). So the ftype decision uses features2 | bad_features2; whether the superblock is rewritten on a ro mount is `unobserved`.
- Ftype is honoured only if MOREBITSBIT is set (xfs_sb.c:~144).

## check: ASCII-CI mount gate
- linux:fs/xfs/xfs_super.c:1818 xfs_fs_fill_super: with CONFIG_XFS_SUPPORT_ASCII_CI warn-once and mount; without it warn and -EINVAL (mount fails).

## check: inode di_format of a directory
- `xfs_dinode_verify_fork` (linux:fs/xfs/libxfs/xfs_inode_buf.c:~395-470): LOCAL requires `di_size <= fork size` (~425-430) and di_nextents == 0 (~436); EXTENTS: nextents <= DFORK_MAXEXT; BTREE: nextents <= max; META_BTREE only with METADIR and the METADATA flag. Failure -> inode read EFSCORRUPTED, so lookup, readdir and open of that directory fail; for the root inode, mount fails (chain `unobserved`).
- A directory with di_format DEV or UUID: rejected by the mode switch in `xfs_dinode_verify` (xfs_inode_buf.c, line `unobserved`).
- A di_size that is not a multiple of the block size: checked only for BLOCK form (`xfs_dir2_format`); leaf and node forms have no such check in the reader.

## check: shortform verify (xfs_dir2_sf_verify)
- Called on load of a local directory: `xfs_ifork_verify_local_data` (linux:fs/xfs/libxfs/xfs_inode_fork.c:670) -> `xfs_dir2_sf_verify` (linux:fs/xfs/libxfs/xfs_dir2_sf.c:698). Failure = -EFSCORRUPTED from the inode read; the directory is unusable. The caller chain from iget is `unobserved`.
- Failure conditions (each __this_address):
  1. `size <= offsetof(hdr, parent)` or `size < xfs_dir2_sf_hdr_size(i8count)` (sf.c:712): di_size smaller than the header (6 bytes with i8count 0, 10 with i8count > 0).
  2. parent ino invalid: `xfs_dir_ino_validate` -> `xfs_verify_dir_ino` (linux:fs/xfs/libxfs/xfs_types.c:130) (sf.c:~719).
  3. per entry: fixed part not inside the buffer (`>= endp`); `namelen == 0`; next entry past endp; stored offset < running offset (starts at `data_first_offset`, so offsets must be non-decreasing, not overlapping the previous entry); entry ino invalid; `ftype >= XFS_DIR3_FT_MAX` (dead: `xfs_dir2_sf_get_ftype` sf.c:134 returns UNKNOWN for a bad byte and reads no byte without the ftype feature).
  4. recounted i8count (parent and entries above 0xFFFFFFFF) must equal `sfp->i8count` (sf.c:~765): i8count nonzero with all inos 32-bit, or zero with a 64-bit ino, is corrupt.
  5. the entry walk must end exactly at endp (count too large or too small for di_size).
  6. `offset + (count+2)*sizeof(leaf_entry) + sizeof(block_tail) > blksize` -> corrupt (would not fit local form).
- Not checked: name bytes ('/' or NUL), duplicate names, ftype versus target, true parent, offsets matching a real block layout, count of 255 (one byte) is fine if it fits.

## check: shortform lookup and readdir
- lookup `xfs_dir2_sf_lookup` (linux:fs/xfs/libxfs/xfs_dir2_sf.c:~815): "." from the inode, ".." from the stored parent, then a linear scan using `xfs_dir2_compname`; ino via `xfs_dir2_sf_get_ino` (sf.c:72: 4 bytes, 8 when i8count). Not found: -ENOENT. No hash is used.
- readdir `xfs_dir2_sf_getdents` (linux:fs/xfs/xfs_dir2_readdir.c:46): emits "." (DT_DIR, ino of dp) and ".." (parent), then entries in stored order with cookie = dataptr of the stored offset (`& 0x7fffffff`); each name checked by `xfs_dir2_namecheck` (readdir.c:120): failure -> -EFSCORRUPTED after earlier names were emitted. d_type by `xfs_dir3_get_dtype` (readdir.c:26-43): DT_UNKNOWN without ftype or for ftype >= MAX. After the last entry pos = datablk+1, offset 0.

## check: block verify (v4 XD2B, v5 XDB3)
- Read: `xfs_dir3_block_read` (linux:fs/xfs/libxfs/xfs_dir2_block.c:139) -> `xfs_da_read_buf` (xfs_da_btree.c:2839) with `xfs_dir3_block_buf_ops`, then `xfs_dir3_block_header_check`.
- `xfs_dir3_block_read_verify` (block.c:69): v5 CRC (`XFS_DIR3_DATA_CRC_OFF`) mismatch -> -EFSBADCRC and nothing else; else `xfs_dir3_block_verify` (block.c:48), EFSCORRUPTED on: (a) magic not the block magic of this fs version (`xfs_verify_magic`: v5 fs accepts only XDB3, v4 only XD2B); (b) v5: uuid != sb_meta_uuid, blkno != buffer daddr, lsn fails `xfs_log_check_lsn`; (c) `__xfs_dir3_data_check`.
- `xfs_dir3_block_header_check` (block.c:119), v5 only: magic must be XDB3 and owner == directory inode, else -EFSCORRUPTED (buffer marked corrupt, directory sick). v4: no owner check.

## check: data block verify (__xfs_dir3_data_check)
- linux:fs/xfs/libxfs/xfs_dir2_data.c:99 `__xfs_dir3_data_check`, called from the block and data verifiers in all builds; every failure EFSCORRUPTED:
  1. magic must be BLOCK or DATA type; BLOCK: `btp->count >= xfs_dir2_data_max_leaf_entries(geo)` fails.
  2. `xfs_dir3_data_end_offset` == 0 (data.c:~1245; BLOCK: start of the leaf array computed from the tail count; DATA: blksize).
  3. bestfree: a slot with length 0 must have offset 0; `bf[0].length < bf[1].length` or `bf[1].length < bf[2].length` fails.
  4. walk from data_entry_offset: fewer than 8 bytes left fails. Unused entry (freetag 0xFFFF): after another unused entry fails; length not 8-aligned fails; past end fails; tag != offset fails; `xfs_dir2_data_freefind_verify` (data.c:491): bestfree ordering and overlap, equal length at matching offset; an entry not in bestfree must be <= bf[2].length; each slot matched at most once.
  5. live entry: namelen == 0 fails; entry past end fails; inumber fails `xfs_verify_dir_ino` (data.c:245); tag != offset fails; ftype check is dead (`xfs_dir2_data_get_ftype` data.c:51 returns UNKNOWN for bad bytes).
  6. BLOCK only: each live entry needs a leaf entry with the same address and hashval = `xfs_dir2_hashname` (an ascii-ci versus case-sensitive hash mismatch fails here).
  7. after the walk `freeseen != 7` fails (every nonempty bestfree slot matched to an unused entry).
  8. BLOCK only: leaf hashvals non-decreasing; count of address-0 leaf entries == `btp->stale`; live entries == `btp->count - btp->stale`.
- Not checked: name bytes (namecheck is readdir only), duplicate names, presence of "." and ".." as first entries, that leaf addresses hit entry starts beyond the per-entry search, leaf entries for nonexistent names (only the live-to-leaf direction plus counts), ftype versus inode.

## check: data block read, leaf and node form (XD2D, XDD3)
- `xfs_dir3_data_read` (linux:fs/xfs/libxfs/xfs_dir2_data.c:~447) -> `xfs_dir3_data_buf_ops`: `xfs_dir3_data_read_verify` (data.c:362): v5 CRC -> EFSBADCRC; else `xfs_dir3_data_verify` (data.c:313): data magic of this fs version, v5 uuid/blkno/lsn, then `__xfs_dir3_data_check`. `xfs_dir3_data_header_check` (data.c:426): v5 magic XDD3 and owner == dir ino.
- Readahead verifier `xfs_dir3_data_reada_verify` (data.c:339) accepts either block or data magic.
- A hole in the data space gives no buffer (no error) from `xfs_da_read_buf`; readdir skips holes (see leaf getdents). Dir blocks larger than an fs block: `xfs_dabuf_map` (xfs_da_btree.c:~2700-2795) maps `fsbcount` fs blocks; a mapping that does not cover the dir block returns -EFSCORRUPTED; the v5 CRC covers the whole dir block.

## check: block-form lookup and readdir
- lookup `xfs_dir2_block_lookup` (xfs_dir2_block.c): hash the name, search the leaf entries, compare via `xfs_dir2_compname` (ci: first case match remembered, exact preferred); stale (address 0) skipped; none -> ENOENT. Body details `unobserved` (not read line by line).
- readdir `xfs_dir2_block_getdents` (linux:fs/xfs/xfs_dir2_readdir.c:140): `dataptr_to_db(pos) > datablk` -> done; reads via `xfs_dir3_block_read` (CRC, EFSCORRUPTED propagate); walks entries in address order to the start of the leaf array, skipping unused and `offset < wantoff`; "." and ".." come out as ordinary data entries; namecheck failure -> -EFSCORRUPTED mid-listing; cookie = dataptr of the entry; end pos = datablk+1.

## check: leaf block verify (LEAF1 and LEAFN)
- `xfs_dir3_leaf_read_verify` (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:235): v5 CRC -> EFSBADCRC; else `xfs_dir3_leaf_verify` (leaf.c:196): (a) `xfs_da3_blkinfo_verify` (linux:fs/xfs/libxfs/xfs_da_btree.c:198): magic of the ops (LEAF1 0xD2F1/0x3DF1 or LEAFN 0xD2FF/0x3DFF by fs version), v5 uuid, blkno, lsn; (b) `xfs_dir3_leaf_check_int` expensive (leaf.c:~140-190): `hdr.count > geo->leaf_max_ents`; LEAF1: entries overlapping the bests array; hashvals decreasing; count of address-0 entries != hdr.stale; LEAF1: an entry whose data block index >= `bestcount`.
- Not checked by the verifier: forw/back of LEAF1, bests versus the data blocks' bestfree, hashes versus names.
- `xfs_dir3_leaf_header_check` (leaf.c:212; in `xfs_dir3_leaf_read` leaf.c:294 and `xfs_dir3_leafn_read` leaf.c:324): v5 magic LEAF1 or LEAFN and owner == dir ino, else EFSCORRUPTED (dir sick).

## check: leaf-form lookup
- `xfs_dir2_leaf_lookup_int` (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1266): read leaf1 at `leafblk`, `xfs_dir2_leaf_search_hash`, loop the entries with equal hash, skip address 0, read the data block via `xfs_dir3_data_read` (errors propagate), take the entry at `dataptr_to_off(address)` with no check that it is an entry start (`unobserved` what happens for a mid-entry address), compare names; exact wins, else first ci match. None -> -ENOENT.
- The bests tail is not consulted on lookup or readdir.

## check: leaf and node readdir (xfs_dir2_leaf_getdents)
- linux:fs/xfs/xfs_dir2_readdir.c:348: pos >= XFS_DIR2_MAX_DATAPTR -> done. Loops while `curoff < XFS_DIR2_LEAF_OFFSET`: only data blocks are read (`xfs_dir2_leaf_readbuf` readdir.c:243: `xfs_iread_extents`, maps the next data block, skips holes, uses `xfs_dir3_data_read` with verifier and header check). Leaf, da node and free blocks are never read, so their corruption is silent for readdir.
- Entries come out in data address order, unused skipped, namecheck as elsewhere; "." and ".." are real data entries. An entry with no leaf entry is listed but cannot be looked up; a leaf entry for a missing name is never listed. A bad data block ends the listing with that error after earlier blocks were emitted.

## check: free index block (XD2F, XDF3)
- `xfs_dir3_free_read_verify` (linux:fs/xfs/libxfs/xfs_dir2_node.c:126): v5 CRC -> EFSBADCRC; else `xfs_dir3_free_verify` (node.c:100): magic of this fs version, v5 uuid/blkno/lsn; nothing more ("XXX: should bounds check").
- `xfs_dir3_free_header_check` (node.c:177, from `__xfs_dir3_free_read` node.c:214): firstdb must equal `(db - freeblk db) * free_max_bests`; `nvalid > free_max_bests`; `nvalid < nused`; v5 owner == dir ino; failure -> EFSCORRUPTED. Bests versus real data blocks are not checked at read.
- The free block is read only on add, remove and addname lookups; plain lookup and readdir never read it (the node lookup code was not read line by line: `unobserved`).

## check: da node verify and node lookup (DA 0xFEBE, DA3 0x3EBE)
- `xfs_da3_node_read_verify` (linux:fs/xfs/libxfs/xfs_da_btree.c:331) dispatches on magic: DA3: CRC -> EFSBADCRC else `xfs_da3_node_verify`; DA: `xfs_da3_node_verify`; attr leaf or LEAFN magic: swaps to that type's ops; anything else -> EFSCORRUPTED.
- `xfs_da3_node_verify` (da_btree.c:221): blkinfo_verify (magic, v5 uuid/blkno/lsn), level == 0, level > XFS_DA_NODE_MAXDEPTH (5), count == 0, count > node_ents (both dir and attr geometry) -> EFSCORRUPTED. No hash-order check, no `before` range check.
- `xfs_da3_node_header_check` (da_btree.c:256): v5 magic DA3 and owner == dir ino.
- Descent `xfs_da3_node_lookup_int` (da_btree.c:1677) from `leafblk`: unknown magic -> EFSCORRUPTED; `nodehdr.level >= XFS_DA_NODE_MAXDEPTH` -> EFSCORRUPTED (a level-5 root passes the verifier but fails lookup); each child's level must equal the expected level (root level - 1, decreasing) else EFSCORRUPTED (catches loops and wrong levels); loop bounded by `path.active <= 5`; binary search by hash, first matching hash, descend to `before`. LEAFN reached ends the descent (header check as above).
- Next-leaf shift `xfs_da3_path_shift` (da_btree.c:2129): re-reads via `xfs_da3_node_read` with header checks (EFSCORRUPTED on failure); forw/back reciprocity is not checked by the reader. Behaviour for a `before` pointing at an unmapped block (NULL buffer, no error) is `unobserved`.

## check: da hashname and ascii-ci hash
- `xfs_da_hashname` (linux:fs/xfs/libxfs/xfs_da_btree.c:2285): per 4 bytes `(n0<<21)^(n1<<14)^(n2<<7)^n3 ^ rol32(hash,28)`; tail of 3, 2, 1 bytes `(n0<<14)^(n1<<7)^n2 ^ rol32(hash,21)`, `(n0<<7)^n1 ^ rol32(hash,14)`, `n0 ^ rol32(hash,7)`; bytes are unsigned.
- `xfs_ascii_ci_hashname` (xfs_dir2.c:~72): per byte `xfrm(c) ^ rol32(hash,7)`; `xfs_ascii_ci_xfrm` folds A-Z only (bytes >= 0x80 unchanged). A ci filesystem hashes differently from a case-sensitive one for names of length >= 2. `xfs_dir2_hashname` (xfs_dir2.c:743) picks by `xfs_has_asciici`; `xfs_dir2_compname` (:753) likewise.
- Dot hashes `xfs_dir_hash_dot` and `xfs_dir_hash_dotdot` from `xfs_dir_startup` (xfs_dir2_block.c:41) use the default hash; used on write, not by the reader.

## check: entry inode number validity
- `xfs_dir_ino_validate` (linux:fs/xfs/libxfs/xfs_dir2.c:219) and `xfs_verify_dir_ino` (linux:fs/xfs/libxfs/xfs_types.c:130): false for a metadata superblock inum (`xfs_is_sb_inum`: rbmino, rsumino, quota inos) or when `xfs_verify_ino` fails (AG beyond agcount, agino outside the AG range, 0). Used for shortform parent and entries on load and for every live data entry in `__xfs_dir3_data_check`. The shortform path warns "Invalid inode number".
- Lookup does not re-validate the returned ino; the iget of an invalid or unallocated inode fails separately (inode area, `unobserved`).

## check: ftype value and against the target
- Reads go through `xfs_dir2_data_get_ftype` (data.c:51) and `xfs_dir2_sf_get_ftype` (sf.c:134): no ftype byte without the feature; with it, a value >= FT_MAX (9) reads as UNKNOWN. Values 0..8 are accepted by every verifier (8 = WHT). So ftype 9 or more is silent.
- The kernel does not compare an entry's ftype with the inode mode on lookup or readdir (readdir returns the stored d_type). `xfs_lookup` (xfs_inode.c) not read: `unobserved`.

## check: name validity (namecheck)
- `xfs_dir2_namecheck` (linux:fs/xfs/libxfs/xfs_dir2.c:727): length >= 256, '/' or NUL -> invalid. Applied only on readdir (sf, block, leaf getdents); not in any verifier. Outcome: -EFSCORRUPTED mid-listing. Names with high bytes, a leading '.', or 255 bytes are valid; `namelen == 0` fails the block and shortform verifiers.

## check: duplicate names
- No read-time check in any form. Lookup returns the first match (shortform: list order; leaf and block: hash then address order, exact preferred over case match); readdir lists all. Behaviour above the VFS `unobserved`.

## check: directory structure not checked by the reader
- Reachability, a directory with two parents, loops, '..' versus the real parent, nlink: no read-time check in the dir code (shortform '..' is returned as stored). Block and leaf forms do not require "." and ".." as first entries. `xfs_lookup` and `xfs_iget` beyond the inode verifier: `unobserved`.

## check: v4 versus v5 directory headers
- v4 data header 16 bytes (magic + bestfree[3]); v5 64 bytes (magic, crc, blkno, lsn, uuid, owner, bestfree[3], pad); block tail 8 bytes (count, stale) in both; leaf header v4 16 / v5 64; free header v4 16 / v5 64; da node header v4 16 / v5 64 (sizes from `xfs_da_mount`, xfs_dir2.c:~124-136; struct definitions in xfs_da_format.h, line `unobserved`).
- Wrong-version magic (v5 magic on a v4 fs and the reverse) is rejected by every verifier through `xfs_verify_magic` (ops magic table indexed by `xfs_has_crc`) -> EFSCORRUPTED.

## check: entry sizes with and without ftype
- Block and data entry size: 8 ino + 1 namelen + name + (1 ftype) + 2 tag, rounded to 8; shortform entry: 1 namelen + 2 offset + name + (1 ftype) + 4 or 8 ino, no padding (`xfs_dir2_data_entsize`, `xfs_dir2_sf_entsize`; definition lines `unobserved`). Shortform offsets are only checked as non-decreasing from `data_first_offset`; they feed readdir cookies.

## check: METADIR directories
- Same verifiers; the ftype-always rule for METADIR is a superblock rule (xfs_format.h:~1208-1226 comment; the check line `unobserved`). Anything else `unobserved`.

## check: PARENT feature
- Directory entries are unchanged; parent pointers are xattrs and no dir-reader check uses them. `unobserved` for any mount-time verification.

## check: empty and emptied directories
- `xfs_dir_isempty` (linux:fs/xfs/libxfs/xfs_dir2.c:~200): di_size 0 -> empty; di_size > fork size -> not empty; else `!sfp->count`. Block, leaf and node directories with no live entries read normally (readdir shows "." and ".." only). A local directory of di_size 0 would fail the sf verifier if verified (whether the verifier runs for if_bytes 0 is `unobserved`).

## check: directory fork in extents versus btree format
- Both go through `xfs_iread_extents` and `xfs_bmap_last_offset` (inside `xfs_dir2_format`); the dir code does not distinguish them. A btree-format fork is read through the bmbt verifiers (bmap area). A bmbt error propagates as EFSCORRUPTED.

## unobserved (not traced in this unit)
- User-space errno of sb verifier failures; iget error path for the root inode; `xfs_lookup` ftype use; bodies of `xfs_dir2_block_lookup_int`, `xfs_dir2_node_lookup`, `xfs_dir2_leafn_lookup_for_entry` and their NULL-buffer handling; the entsize definitions; older eras.
