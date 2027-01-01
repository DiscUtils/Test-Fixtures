# Trace: xfs_repair as checker of directories (xfsprogs-dev v7.3.0)

Source: `xfsprogs-dev:repair/`. Pointer form `file:line symbol`. "-n" = `no_modify` set; "default" = repair mode (`!no_modify`). Messages go through `do_warn` (the run goes on). The exit status from the findings is set elsewhere and is `unobserved` here; rules section 3 gives the mapping (-n exit 1 when something is found). Reader = this checker only; the kernel's directory reader is the other trace.

## flow: where directory blocks are checked
- Phase 3 (inode discovery, `ino_discovery=1`) and phase 4 (`ino_discovery=0`) call `process_dinode_int`, which calls `repair/dinode.c:3682 process_dir2`. A nonzero return prints `problem with directory contents in inode %llu` and goes to `clear_bad_out`. Default clears the inode (`dinode.c:3734 clear_dinode`); the inode is then free and its entries are junked later as "free" or "non-existent". -n clears nothing.
- `dir2.c:1480 process_dir2` picks the form. `di_size <= DFORK_DSIZE` and `di_format == LOCAL` is shortform (`dir2.c:1507`). `last == fsbcount` with extents or btree is block (`dir2.c:1512`). `last >= leafblk + fsbcount` with extents or btree is leaf or node (`dir2.c:1518`; node if `last > leafblk + fsbcount`). Anything else prints `bad size/format for directory %llu` and returns 1 (`dir2.c:1525`).
- Phase 6 `phase6.c:3022 process_dir_inode` re-checks each directory with the incore tables. Shortform uses `shortform_dir2_entry_check` (`phase6.c:3122`), other forms `longform_dir2_entry_check` (`phase6.c:3101`). Then it handles `.`/`..` and orphans.
- Phase 3/4 checks fix in place (junk an entry by marking name[0] as `/`). Phase 6 rebuilds (`longform_dir2_rebuild`) or deletes.

## check: shortform bad entry count / empty
- `dir2.c:204 process_sf_dir2`: if `count * entsize + hdr_size(0) > max_size` or `count == 0`, then `num_entries = 0xFF` and entries are walked until `di_size` is used up. The count is then corrected by the sync below (`dir2.c:459`). No message of its own.
- An empty dir (count 0) passes: the loop ends at `di_size` and `sfp->count != i` is false.

## check: shortform entry references bad inode
- `dir2.c:214-260 process_sf_dir2` junk reasons, in order: `current` (lino == ino), `invalid` (`libxfs_verify_dir_ino` false). Then, if not a metadir: `realtime bitmap`, `realtime summary`, `user quota`, `group quota`, `project quota`, `metadata directory root`, `realtime rmap`, `realtime refcount`. Then the incore inode record: `free` (only when `!ino_discovery`); no record means it is added to the uncertain list in discovery, else `non-existent`.
- Message: `entry "%s" in shortform directory %llu references %s inode %llu` (`dir2.c:326`).
- default: the entry is cut out by memmove, `di_size` reduced, `count` decremented, and `junking entry "%s" in directory inode %llu` printed. -n: `would have junked entry "%s" in directory inode %llu` (`dir2.c:434-438`).

## check: shortform entry namelen zero or past end of dir
- `dir2.c:343-355`: `namelen == 0` gives `is zero length`; entry end > `di_size` gives `extends past end of dir`. Message `entry #%d %s in shortform dir %llu` then `, junking %d entries` (default) or `, would junk %d entries` (-n). The loop stops and drops this entry and all later ones (count and size corrected afterwards).

## check: shortform entry name has illegal character
- `dir2.c:366 process_sf_dir2` via `libxfs_dir2_namecheck` (NUL or `/` in the name): `entry contains illegal character in shortform dir %llu`; the entry is junked as above (`dir2.c:370`).

## check: shortform entry offset out of order / offsets too high
- `dir2.c:374-377`: stored offset < running offset (starts at `data_first_offset`) gives `entry contains offset out of order in shortform dir %llu` and `bad_offset=1`.
- `dir2.c:508-512`: `offset + (count+2)*sizeof(leaf_entry) + sizeof(block_tail) > blksize` gives `directory %llu offsets too high` and `bad_offset=1`.
- bad_offset: default prints `corrected entry offsets in directory %llu` and runs `process_sf_dir2_fixoff` (`dir2.c:122`), which renumbers offsets from `data_first_offset`. -n prints `would have corrected entry offsets in directory %llu` (`dir2.c:519-523`).

## check: shortform count, i8count and size sync
- `dir2.c:459-467`: `sfp->count != i` gives, in default, `corrected entry count in directory %llu, was %d, now %d` and sets the count; in -n `would have corrected entry count in directory %llu from %d to %d`.
- `dir2.c:475-482`: `i8count` is recomputed (parent counted at start, plus each lino > `XFS_DIR2_MAX_SHORT_INUM`). A mismatch gives `corrected i8 count in directory %llu, was %d, now %d` or `would have corrected i8 count ...`. When the new i8 is 0, `process_sf_dir2_fixi8` (`dir2.c:78`) repacks 8-byte inode numbers to 4 bytes and the size shrinks.
- `dir2.c:493-501`: end of the last entry != `di_size` gives `corrected directory %llu size, was %lld, now %ld` or `would have corrected directory %llu size from %lld to %ld`.
- Phase 6 repeat (`phase6.c:2895-2933 shortform_dir2_entry_check`): `would fix i8count in inode %llu` / `fixing i8count in inode %llu`; `setting size to %lld bytes to reflect junked entries`.

## check: shortform parent (..) bad or self or root mismatch
- Only when `ino_discovery` (`dir2.c:547` returns early otherwise).
- Parent invalid and ino != root: `bogus .. inode number (%llu) in directory inode %llu, ` then default `clearing inode number` (the parent in the header is set to the root inode so the verifier passes; phase 6 resets it) or -n `would clear inode number` (`dir2.c:550-560`). `*parent = NULLFSINO`.
- ino == root and parent != ino: default `corrected root directory %llu .. entry, was %llu, now %llu` and writes ino; -n `would have corrected root directory %llu .. entry from %llu to %llu` (`dir2.c:567-578`).
- parent == ino, ino not root nor metadir root: `bad .. entry in directory inode %llu, points to self, ` then `clearing inode number` or `would clear inode number` (`dir2.c:586-600`).

## check: shortform phase 6 entry checks (references, dup, connected, ftype)
- `phase6.c:2558 shortform_dir2_entry_check`: with `dotdot_update` set only `..` is rewritten: `setting .. in sf dir inode %llu to %llu` or `would set .. in sf dir inode ...` (`phase6.c:2595-2608`).
- -n only: a zero namelen, or an entry past `di_size` on the last entry, is tolerated (`phase6.c:2642-2680`); an invalid inode number is skipped (`phase6.c:2693`). In default these were already removed in phase 3/4 (asserts).
- Same entry texts as the longform branch; `shortform_dir2_junk` (`phase6.c:2505`) removes the entry and marks the hash entry junk: `... references non-existent inode`, `points to free inode`, `in regular dir %llu points to a metadata inode`, `in metadata dir %llu points to a regular inode`, `%s (ino) in root is not a directory` for `lost+found` in root that is not a dir (`phase6.c:2703-2767`), `already points to ino` (duplicate name, `phase6.c:2791`), `references already connected inode` (second link to a directory, `phase6.c:2813-2822`), `not consistent with .. value (%llu) in inode %llu` (`phase6.c:2838`). `doesn't have a .. entry, will set it in ino %llu.` (parent unknown, schedules `add_dotdot_update`, `phase6.c:2829`). Each junk line ends `junking entry` (default) or `would junk entry` (-n).
- ftype (only with `xfs_has_ftype`), `phase6.c:2852-2877`: stored ftype != the inode's ftype gives, in default, `fixing ftype mismatch (%d/%d) in directory/child inode %llu/%llu` and a rewrite; in -n `would fix ftype mismatch ...`.

## check: block directory block not found / unreadable / corrupt / bad magic
- `dir2.c:1021 process_block_dir2`: no extent for block `datablk` gives `block %u for directory inode %llu is missing` and return 1. A failed read gives `can't read block %u for directory inode %llu`. `b_error == -EFSCORRUPTED` (verifier failed: bad magic, owner, bestfree, block tail and so on) gives `corrupt directory block %u for inode %llu` and return 1 (`dir2.c:1048-1068`). Return 1 leads to `problem with directory contents` and the inode is cleared in default (see flow).
- Magic not DIR2/DIR3 BLOCK: `bad directory block magic # %#x in block %u for directory inode %llu` (warns only, `dir2.c:1074-1078`).
- CRC error (`-EFSBADCRC`, v5): `corrupt directory block %u for inode %llu`; the block is marked dirty so it is rewritten with a good CRC in default (`dir2.c:1093-1105`); -n warns only.
- The block is read with the block verifier (libxfs `xfs_dir3_block_buf_ops`); on v5 it also checks CRC, owner, blkno, uuid. Phase 6 `check_dir3_header` repeats owner, blkno and uuid (see `check: v5 block header owner, blkno, uuid`).

## check: data block entry walk (corrupt block)
- `dir2.c:660-709 process_dir2_data` walks free tags (length 0, past the end, not a multiple of 8 (`XFS_DIR2_DATA_ALIGN`), or tag != offset: stop) and entries (entry past the end, or tag != offset: stop). `ptr != endptr` gives `corrupt block %u in directory inode %llu` then `will junk block` (default) or `would junk block` (-n), return 1 (`dir2.c:701-708`). For a block dir the caller then fails the directory (return 1, inode cleared). For a leaf/node dir the block is skipped and other good blocks still count (`dir2.c:1445`); `good == 0` returns 1.
- Phase 6 repeats the walk (`phase6.c:1588-1649`): corrupt gives `corrupt block %u in directory inode %llu: ` then `junking block` (calls `dir2_kill_block`, `phase6.c:1414`, which removes the block and shrinks the dir) or `would junk block` (-n). A block holding only one free area from data start to end is `empty data block %u ...` (same actions) (`phase6.c:1607-1634`).

## check: data block entry inode number (phase 3/4)
- `dir2.c:714-851`: same reasons list as shortform: `invalid`, realtime bitmap/summary, user/group/project quota, metadata directory root, realtime rmap/refcount, `non-existent`, `free` (not in discovery). Message `entry "%s" at block %d offset %ld in directory inode %llu references %s inode %llu` (`dir2.c:806`).
- Entries with name[0] == `/` are skipped when `!ino_discovery` (already cleared).
- default: `\tclearing inode number in entry at offset %ld...` sets name[0] to `/` (junk mark) and marks the block dirty; -n: `\twould clear inode number in entry at offset %ld...` (`dir2.c:840-851`).
- namelen 0: `entry at block %u offset %ld in directory inode %llu has 0 namelength` (no space before "has" in the source string); default sets namelen 1 and clears (`dir2.c:828-836`).
- `.` and `..` entries are never cleared for these reasons (`dir2.c:817-822`).

## check: data block illegal name
- `dir2.c:859-866`: only in discovery: `entry at block %u offset %ld in directory inode %llu has illegal name "%s": ` then the generic `clearing entry` (default) or `would clear entry` (-n) (`dir2.c:984-991`). `libxfs_dir2_namecheck` rejects `/` and NUL.

## check: data block . and .. entries (phase 3/4)
- `..`, first one: `ino == ent_ino` and not root/metadir gives `bad .. entry in directory inode %llu, points to self: ` then `clearing entry` or `would clear entry` (`dir2.c:889-897`). Root with `..` != self gives `bad .. entry in root directory inode %llu, was %llu: ` then `correcting` (writes ino) or `would correct` (`dir2.c:902-913`). Not junk and `*parent` invalid gives `bad .. entry in directory inode %llu, was %llu: ` then `correcting` or `would correct` (`dir2.c:920-931`; phase 6 does the real fix). Second `..`: `multiple .. entries in directory inode %llu: ` then clearing entry (`dir2.c:941`).
- `.`, first: `ent_ino != ino` gives `bad . entry in directory inode %llu, was %llu: ` then `correcting` (writes ino) or `would correct` (`dir2.c:953-963`). Second: `multiple . entries in directory inode %llu: ` then clearing entry (`dir2.c:966`).
- Any other entry with `ent_ino == ino`: `entry "%s" in directory inode %llu points to self: ` then clearing entry (`dir2.c:975-979`).
- Shortform dirs set `dot = dotdot = 1` (implicit) (`dir2.c:1509`).
- Missing entries, after the walk in `process_dir2`: `no . entry for directory %llu` (`dir2.c:1531`); `no .. entry for directory %llu` (non-root); `no .. entry for root directory %llu` (sets `need_root_dotdot`; phase 6 prints `recreating root directory .. entry` or `would recreate root directory .. entry`, `phase6.c:2993`); `no .. entry for metaino directory %llu` (metadir). In phase 6 a missing `.`: default `creating missing "." entry in dir ino %llu`, -n `would create missing "." entry in dir ino %llu` (`phase6.c:3171-3181`; shortform dirs never need it).

## check: data block bestfree table
- `dir2.c:646-659, 1001-1012`: bestfree[0..2] with length 0 must have offset 0; lengths must be non-increasing; each free region must be in bestfree (else its length must be <= bf[2].length); no two consecutive free regions (`lastfree`); all three slots seen. Failure: `bad bestfree table in block %u in directory inode %llu: ` then `repairing table` (default; `libxfs_dir2_data_freescan` rebuilds, block marked dirty) or `would repair table` (-n). Does not fail the directory.
- Phase 6: two adjacent free entries give `directory inode %llu block %u has consecutive free entries: ` then `joining together` or `would join together` (`phase6.c:1690-1705`).

## check: phase 6 data block magic
- `phase6.c:1662`: block magic != the magic wanted for the fs version (DIR3 on v5, DIR2 on v4; block or data kind) gives `bad directory block magic # %#x for directory inode %llu block %d: ` then `fixing magic # to %#x` (default) or `would fix magic # to %#x` (-n) (`phase6.c:1662-1671`). A DIR2 magic on a v5 fs also fails the read verifier first.

## check: v5 block header owner, blkno, uuid
- `phase6.c:2002 __check_dir3_header`: owner != ino gives `expected owner inode %llu, got %llu, directory block %llu`; blkno != daddr gives `expected block %llu, got %llu, directory inode %llu`; uuid != `sb_meta_uuid` gives `wrong FS UUID, directory inode %llu block %llu`. Each returns 1. For a block-format directory `longform_dir2_entry_check` jumps to `out_fix` (rebuild); for data blocks of leaf/node dirs it sets `fixit` and continues (`phase6.c:2439-2449`). Callers: `check_dir3_header` (data, free blocks) and `check_da3_header` (leaf1, leafn, node) (`phase6.c:2037-2058`).

## check: phase 6 read of data, leaf, free blocks
- `phase6.c:127 dir_read_buf`: read with the verifier; on `EFSBADCRC` or `EFSCORRUPTED` re-read without the verifier and add 1 to `crc_error` (`fixit`), so a bad CRC or a failed verifier means rebuild. Other read errors are returned.
- Data block read error: `can't read data block %u for directory inode %llu error %d` (block dir: rebuild; leaf/node: skip) (`phase6.c:2414-2431`). Data block address not valid (`libxfs_verify_dablk`): `invalid dir data block 0x%llx`, rebuild (`phase6.c:2401`). Missing first block: rebuild (`phase6.c:2394`).
- Leaf: `leaf block %u for directory inode %llu bad CRC` (read error CRC/corrupt/fixit) (`phase6.c:2085`); another leaf read error: `can't read block %u for directory inode %llu, error %d` via `do_error` (exits, abort) (`phase6.c:2090`). Node form: `can't read leaf block %u ... error %d`, `can't read freespace block %u ... error %d`, `invalid dir leaf block 0x%llx`, `invalid dir free block 0x%llx`, each returns 1 (rebuild).

## check: leaf (single leaf block) header and tail
- `phase6.c:2064 longform_dir2_check_leaf`: leaf1 block at `leafblk`. Bad magic (not LEAF1), `forw` or `back` != 0, `count < stale`, `count > leaf_max_ents`, or entries running into the bests array give `leaf block %u for directory inode %llu bad header` (`phase6.c:2102-2112`).
- bestcount != number of data blocks (`freetab->nents`), or any `bests[i]` != the computed largest free length, gives `leaf block %u for directory inode %llu bad tail` (`phase6.c:2128-2139`).
- The leaf entry hash table is checked by `dir_hash_check` (next section). Any of these returns 1, which sets `fixit`.

## check: leaf/block hash table vs data entries
- `phase6.c:383 dir_hash_see_all`, `:346 dir_hash_see`, `:256 dir_hash_check`. For each non-stale leaf entry: address has no data entry gives `no data entry`; address seen twice gives `duplicate leaf`; `hashval` != hash of the data entry name (`libxfs_dir2_hashname`, ASCII-CI aware) gives `hash value mismatch`; stale entry count != header stale gives `bad stale count`; a data entry never seen in the leaf gives `no leaf entry` (`phase6.c:274`).
- Message: `bad hash table for directory inode %llu (%s): ` then `rebuilding` (default) or `would rebuild` (-n) (`phase6.c:279-284`). Applies to block dirs (tail entries, `phase6.c:2462-2474`), leaf dirs, and node dirs (`phase6.c:2250`).
- Duplicate names inside the directory: `dir_hash_add` (`phase6.c:157`): same hash, same length, same bytes returns the first inode and marks the later entry junk: `entry "%s" (ino %llu) in dir %llu already points to ino %llu, ` then `junking entry` or `would junk entry` (`phase6.c:1823-1836`). Duplicate address: `duplicate addrs %u in directory!` (`phase6.c:210`). Comparison is bytewise; case-insensitive comparison on ASCII-CI is `unobserved`.

## check: node directory leaf and free blocks
- `phase6.c:2149 longform_dir2_check_node`: blocks in `[leafblk, freeblk)`: unknown magic (not LEAFN, not DA node) gives `unknown magic number %#x for block %u in directory inode %llu`; DA node blocks are skipped; `count > leaf_max_ents` or `count < stale` gives `leaf block %u for directory inode %llu bad header` (`phase6.c:2203-2243`); entries go into the hash table (any non-OK result returns 1).
- Free blocks from `freeblk`: bad magic, wrong `firstdb`, or `nvalid < nused` gives `free block %u for directory inode %llu bad header`; `bests[i]` != the computed free length (or index beyond the data blocks) gives `free block %u entry %i for directory ino %llu bad`; used count != `nused` gives `free block %u for directory inode %llu bad nused`; a computed free entry covered by no free block gives `missing freetab entry %u for directory inode %llu` (`phase6.c:2279-2329`). All return 1 and cause a rebuild.

## check: phase 4 node directory: da btree and leaf level (da_util.c)
- `dir2.c:1319 process_node_dir2` calls `da_util.c:83 traverse_int_dablock`, which descends interior nodes from `leafblk`. Messages (`%s` is `dir`): `can't read %s block %u for inode %llu` (`da_util.c:132`), `corrupt %s tree block %u for inode %llu` (`:140`), `found non-root LEAFN node in inode %llu bno = %u` (`:154`), `bad %s magic number 0x%x in inode %llu bno = %u` (`:165`), `bad %s record count in inode %llu, count = %d, max = %d` (`:174`), `bad header depth for directory inode %llu` (`:188`), `bad %s btree for inode %llu` (`:199`).
- `da_util.c:474 verify_da_path` and `:293 verify_final_da_path` (each level): `can't get map info for %s block %u of inode %llu` (`:550`), `can't read ...` (`:561`), `corrupt %s tree block` (`:567`), `bad magic number %x in %s block %u for inode %llu` (`:584`), `bad back pointer in %s block %u ...` (`:591`), `entry count %d too large in %s block %u ...` (`:597`), `bad level %d in %s block ...` (`:604`), `bad checksum in %s tree block %u for inode %llu` (`:630`). Hashval mismatch: `correcting bad hashval in interior %s block` (default, fixes the node entry) or `would correct bad hashval in interior %s block` (-n) (`:676-684`; non-leaf variant `:381-389`). Also `%s block used/count inconsistency - %d/%hu` (`:326`), `%s block hashvalue inconsistency, expected > %u / saw %u` (`:336`), `bad %s forward block pointer, expected 0, saw %u` (`:344`).
- Leaf level (`dir2.c:1162 process_leaf_level_dir2`): `can't map block %u for directory inode %llu`, `can't read file block %u ...`, `corrupt directory leafn block %u for inode %llu`, `bad directory leaf magic # %#x for directory inode %llu block %u` (`dir2.c:1198-1229`). Entry checks (`dir2.c:1116-1153`): `bad entry count in block %u of directory inode %llu` (entries past the block end), `bad hash ordering in block %u ...` (non-stale hash < last), `bad stale count in block %u ...`. Also `bad sibling back pointer for block %u in directory inode %llu` (`dir2.c:1255`), `bad hash path in directory %llu` (`dir2.c:1295`), and `bad checksum for directory leafn block %u for inode %llu` (default rewrites the block, `dir2.c:1275-1280`).
- A failure in `process_node_dir2` calls `dir2_add_badlist(ino)`; the dir is not failed in phase 4 (`dir2.c:1468`). Phase 6 sees `dir2_is_badino` and rebuilds the directory (`phase6.c:2458`).
- Node dir data blocks (`dir2.c:1379 process_leaf_node_dir2`): `block %llu for directory inode %llu is missing`, `can't read block %llu ...`, `corrupt directory data block %llu for inode %llu`, `bad directory block magic # %#x in block %llu for directory inode %llu` (warns), and a bad CRC gives `bad checksum in directory data block %llu for inode %llu` (block dirty, rewritten in default). A leaf/node dir with no good data block (`good == 0`) returns 1 (inode cleared in default).

## check: directory rebuild (phase 6)
- Triggers (`phase6.c:2458`, `:2487`): `fixit` set by a CRC or verifier failure, `*num_illegal`, a bad-listed dir, `need_dot`, a header check failure, a hash check failure, a leaf/node check returning 1, or `dotdot_update`.
- default: `rebuilding directory inode %llu` (`phase6.c:1297`), frees all dir blocks (`libxfs_bunmapi`, `:1327`), `libxfs_dir_init` writes a fresh dir with the right parent, then re-adds each non-junk entry from the hash table with `libxfs_dir_createname` (`:1380`). The result is a valid dir with junk entries dropped, entries in the old order, and hash table and bests regenerated. Errors: `xfs_bunmapi failed -- error - %d`, `xfs_dir_init failed -- error - %d`, `name create failed (%d) during rebuild` (`:1330-1391`).
- -n: `would rebuild directory inode %llu` (`phase6.c:2493`), nothing written.

## check: phase 6 entry targets (non-existent, free, metadata, lost+found, dup, ftype)
- Longform, `phase6.c:1499 longform_dir2_entry_check_data`, per entry (names starting `/` skipped): `entry "%s" in directory inode %llu points to non-existent inode %llu, ` (`:1738`); `... points to free inode %llu, ` (`:1755`); `entry "%s" in regular dir %llu points to a metadata inode %llu, ` (`:1771`); `entry "%s" in metadata dir %llu points to a regular inode %llu, ` (`:1787`); `lost+found (ino %llu) in root (%llu) is not a directory, ` (`:1805`; a `lost+found` entry in root that is a directory sets `orphanage_ino`, `:1816`); duplicates (`:1828`). Each goes through `entry_junked`: `junking entry` (default marks name[0] `/`, dropped at rebuild) or `would junk entry` (-n) (`phase6.c:1212-1227`).
- `..` not in the first block: `entry "%s" (ino %llu) in dir %llu is not in the the first block, ` (the source has "the the") (`:1859`). `.` not the first entry: `entry "%s" in dir %llu is not the first entry, ` (`:1892`).
- ftype (`xfs_has_ftype`): `check_longform_ftype` (`:1453`): `fixing ftype mismatch (%d/%d) in directory/child inode %llu/%llu` or `would fix ftype mismatch ...`.
- Directory targets: already reached gives `entry "%s" in dir %llu points to an already connected directory inode %llu` then `\twill clear entry "%s"` or `\twould clear entry "%s"` (`:1944-1982`). Parent unknown (NULLFSINO) gives `entry "%s" in dir ino %llu doesn't have a .. entry, will set it in ino %llu.` (`:1954`; the child's `..` is scheduled for update, then `update_missing_dotdot_entries`, `phase6.c:3347`, rebuilds the child). Parent != this dir gives `entry "%s" in dir inode %llu inconsistent with .. value (%llu) in ino %llu` and clears the entry (`:1964`). In -n with parent == 0: `unknown parent for inode %llu` (`:1929`).

## check: disconnected inodes and lost+found
- `phase6.c:3243 check_for_orphaned_inodes`: after traversal every used inode not reached from the root prints `disconnected dir inode %llu, ` or `disconnected inode %llu, ` then default `moving to lost+found` or -n `would move to lost+found` (`:3264-3273`). Root not a dir or free: `reinitializing root directory` or `would reinitialize root directory` (`phase6.c:3648-3656`, `mk_root_dir`, `:709`).
- `mk_orphanage` (`phase6.c:800`), default only: looks up `lost+found` in root (`libxfs_dir_lookup`) and reuses it when the name exists (`:842`; no directory check there; that is done in the root entry scan, `:1805`). Else it creates a directory `lost+found`, mode `S_IFDIR | 0755`, ftype DIR, in root: allocates an inode (`libxfs_dialloc`, `:854`), adds the name, and bumps the root link count (`:917`). Errors via `do_error`: `%s inode allocation failed %d`, `can't make %s, createname error %d`, `%s directory creation failed -- bmapf error %d`.
- `mv_orphanage` (`phase6.c:1024`): the name is the decimal inode number; if taken, `<ino>.<n>` with n incremented (`:1059`). A directory with no `..` gets one pointing at lost+found plus links; otherwise the name is added and `..` replaced with lost+found if it differs (`:1074-1165`). A non-directory gets the name and nlink 1 (`:1170-1200`). Metadir inode content is truncated first (`:1069 trunc_metadata_inode`). Errors: `name create failed in lost+found (%d)`, `creation of .. entry failed (%d)`, `name replace op failed (%d)`, `orphanage name create failed (%d)`.
- Verdict per rules section 3: -n reports it (problem left); default repairs to a connected fs; the next -n should be clean.

## check: phase 6 root directory and metadir root
- `fix_dotdot` (`phase6.c:2971`), default: recreates `..` in the root and metadir root when `need_root_dotdot` or `need_metadir_dotdot` is set: `recreating root directory .. entry`, or `would recreate root directory .. entry` under -n. Error: `can't make ".." entry in %s inode %llu, createname error %d`.
- Metadir (v5 with metadir): in default the metadata directory tree is always rebuilt (`phase6.c:3660-3670 mk_metadir`; `reinitializing metadata root directory` when missing). Fixture details `unobserved`; this belongs to the `metadir` area.

## unobserved
- Exit status of each check (set outside this unit's files; rules section 3 gives the mapping).
- Parent pointer checks (`dir_hash_add_parent_ptrs` `phase6.c:2939`, `check_parent_ptrs`): owned by the attr/pptr trace.
- Case-insensitive name equality on ASCII-CI directories (only `libxfs_dir2_hashname` was named).
- libxfs verifier internals (`xfs_dir3_block_buf_ops`, `xfs_dir3_data_buf_ops`, `xfs_dir3_leaf1_buf_ops`, `xfs_dir3_leafn_buf_ops`, `xfs_dir3_free_buf_ops`): owned by the kernel directory trace; here only their verdict (`EFSCORRUPTED`, `EFSBADCRC`) is used.
- Older xfsprogs eras: no stub named one.
