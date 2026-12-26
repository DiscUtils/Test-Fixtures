# Writer trace: the Linux driver writing directories, attributes, symlinks and parent pointers

Source: `linux` v7.3, `fs/xfs/`. Pointers are `linux:path:line symbol`. Read from source; nothing was run.
Behaviour of kernels older than v7.3: unobserved. `bs` = filesystem block size, `dbs` = directory block size,
LITINO = inode size minus the core (v5 512: 336; v4 256: 156) (linux:fs/xfs/libxfs/xfs_format.h:1093 XFS_LITINO).

## Fork sizes: what "fits in the inode" means

- Condition: data fork size = `i_forkoff * 8` when an attr fork exists, else LITINO; attr fork size = LITINO - `i_forkoff * 8` (linux:fs/xfs/libxfs/xfs_inode.h:138-150).
- Default fork offset: 256-byte inodes LITINO - bmdr_space(2); all larger inodes bmdr_space(12) = 196 (linux:fs/xfs/libxfs/xfs_bmap.c:101-107 xfs_bmap_compute_attr_offset; linux:fs/xfs/libxfs/xfs_bmap_btree.h:185-189; linux:fs/xfs/libxfs/xfs_types.h:101-102). So `i_forkoff` 24, data fork 192 bytes, on every v5 inode of 512 bytes or more; 15 (120 bytes) on v4 256. The DEV case is 8 bytes (linux:fs/xfs/libxfs/xfs_bmap.c:202-208 xfs_default_attroffset).
- With parent pointers every new file, directory and symlink that has a parent gets an attr fork at creation: forkoff = default, format EXTENTS with 0 extents, ATTR feature set (linux:fs/xfs/libxfs/xfs_inode_util.c:255-263 xfs_icreate_want_attrfork; linux:fs/xfs/libxfs/xfs_inode_util.c:348-355). Unlinkable inodes are excluded; security xattrs can also ask for the fork (linux:fs/xfs/xfs_iops.c:214, :225).
- Wrong assumption: "a fresh v5 512-byte inode has 336 bytes of data fork". Under the mkfs v7.3.0 default `-n parent=1` it has 192. 336 needs `-n parent=0`. Whether the mkfs-made root directory has an attr fork: unobserved.

## Directory geometry and hashing

- `dbs = bs << sb_dirblklog`; v5 data header 64, v4 16; leaf capacity `(dbs - leaf header) / 8`; free-block capacity `(dbs - free header) / 2`; da node entries from the block size; join threshold `magicpct` 37% (linux:fs/xfs/libxfs/xfs_dir2.c:110-168 xfs_da_mount).
- Data entry size = round_up(9 + namelen + 2 (tag) + 1 (ftype), 8) (linux:fs/xfs/libxfs/xfs_dir2_priv.h:200-211). Shortform entries use 4- or 8-byte inode numbers (linux:fs/xfs/libxfs/xfs_dir2_sf.c:41).
- ftype bytes are written only with the ftype feature (always on v5) (linux:fs/xfs/libxfs/xfs_dir2_priv.h:200-211).
- Name hash: 4 bytes at a time, rotate (linux:fs/xfs/libxfs/xfs_da_btree.c:2285-2310 xfs_da_hashname); dir entry point xfs_dir2_hashname (linux:fs/xfs/libxfs/xfs_dir2.c:743).

## ascii-ci hashing and comparison

- Condition: the asciici feature makes hashname use `rol32(hash, 7)` per folded byte (linux:fs/xfs/libxfs/xfs_dir2.c:72-81 xfs_ascii_ci_hashname, :743); compare folds too and reports XFS_CMP_CASE (linux:fs/xfs/libxfs/xfs_dir2.c:84-106, :752).
- Default: off; mkfs `-n version=ci`. The kernel needs ascii-ci support built in: unobserved here (not read).
- Folding covers A-Z **and** 0xC0-0xD6 and 0xD8-0xDE (Latin-1 upper case), by subtracting `'A' - 'a'` (linux:fs/xfs/libxfs/xfs_dir2.h:294-309 xfs_ascii_ci_need_xfrm).
- Wrong assumption: "only ASCII letters fold". 0xC9 and 0xE9 collide.

## Which directory form an inode has

- Condition (linux:fs/xfs/libxfs/xfs_dir2.c:265-292 xfs_dir2_format): local data fork = shortform (:277); else if the last mapped data offset is exactly one directory block = block (:284-290, di_size must be `dbs`); else if it equals the leaf offset plus one directory block = leaf (:292); else node.
- The form follows the extent map, not a flag. Create, remove and replace dispatch on it (linux:fs/xfs/libxfs/xfs_dir2.c:298-316, :469-484, :525-541).
- di_size counts data blocks only; leaf and free blocks never, and removing the last data block lowers it (linux:fs/xfs/libxfs/xfs_dir2.c:636-642, :704-721).

## Shortform add, and the largest shortform directory

- Condition: if the new size exceeds `xfs_inode_data_fork_size` or `xfs_dir2_sf_addname_pick` returns 0, convert to block and add there (linux:fs/xfs/libxfs/xfs_dir2_sf.c:364, :407-421 xfs_dir2_sf_addname). Shortform add never moves `i_forkoff`.
- Pick: `used = offset + (count + 3) * 8 + 8`; `used + (holefit ? 0 : size) > dbs` = 0 (convert) (:636); an inumber-width change = 2; `used + size > dbs` = 2 (fill a hole); else 1 append (linux:fs/xfs/libxfs/xfs_dir2_sf.c:591-653).
- Hard insert places the entry in the first offset hole, so order in the fork follows the stored offsets, not creation (linux:fs/xfs/libxfs/xfs_dir2_sf.c:504-581, :535-546). Easy add appends (:454).
- Bytes: the largest di_size is the data fork size: 192 with an attr fork at the default offset, LITINO without one.

## Shortform remove and replace

- Remove closes the gap with memmove and decrements count; the other entries keep their stored offsets (linux:fs/xfs/libxfs/xfs_dir2_sf.c:917-990, :965-967).
- Replace that would not fit after widening inumbers converts to block: `if_bytes + (count + 1) * 4 > fork size` (linux:fs/xfs/libxfs/xfs_dir2_sf.c:996-1010, :1016-1124).

## i8count: 8-byte inode numbers in shortform

- Condition: inumber above XFS_DIR2_MAX_SHORT_INUM and `i8count == 0` upgrades every inumber; growth includes `(count + 2) * 4` (linux:fs/xfs/libxfs/xfs_dir2_sf.c:394-399; :1203 xfs_dir2_sf_toino8).
- Back: removing the only large inumber (`i8count == 1`) rewrites to 4-byte (linux:fs/xfs/libxfs/xfs_dir2_sf.c:982-986; :1131-1195 toino4). The parent inumber counts.
- Wrong assumption: "i8count counts only the entries". It includes the parent inumber. Getting an inumber above 32 bits on a given fixture: unobserved.

## Shortform to block

- Condition: see shortform add; also a fork offset change that leaves the directory too big (adding an attr fork) (linux:fs/xfs/libxfs/xfs_bmap.c:960-990 xfs_bmap_add_attrfork_local, :970-978).
- Bytes: entries are copied at their stored shortform offsets, gaps become unused entries (linux:fs/xfs/libxfs/xfs_dir2_block.c:1076-1277, :1217-1260, :1228-1238); `.` and `..` are added (:1177-1202); leaf array sorted by hash (:1268); tail count = sf count + 2, stale 0 (:1160-1162).
- Wrong assumption: "a freshly converted block directory has no holes". It inherits the shortform removals' holes.

## Block form: add, stale entries and compaction

- Add condition: no room means block to leaf (linux:fs/xfs/libxfs/xfs_dir2_block.c:357-593, :423-434). A stale leaf slot nearest the insert point is reused (:515-553), else the leaf array grows downward (:474-512).
- Compaction: only when the space test needs it (linux:fs/xfs/libxfs/xfs_dir2_block.c:194-297); it keeps exactly one stale entry, the highest, and frees `(stale - 1) * 8` bytes (:305-351).

## Block form: remove and free-space coalescing

- Remove: the data entry becomes unused, `tail.stale++`, the leaf entry keeps its hashval with address 0, count unchanged (linux:fs/xfs/libxfs/xfs_dir2_block.c:785-858, :833, :838).
- Coalescing: merged with the previous and following unused regions, bestfree updated (linux:fs/xfs/libxfs/xfs_dir2_data.c:866, :899-901, :909-912, :922). Only adjacent removals coalesce; there are 3 bestfree slots.

## Block to shortform

- Condition: after a removal, if `xfs_dir2_block_sfsize` is at most the data fork size (linux:fs/xfs/libxfs/xfs_dir2_block.c:851-858). Adds and replaces do not do this.
- Size = header(i8count) + count * 3 + names (+ ftype) + count * (4 or 8); count excludes `.` and `..`, i8count includes `..` (linux:fs/xfs/libxfs/xfs_dir2_sf.c:167-249, :240).
- Bytes: entries keep their data-block offsets as shortform offsets; the block is freed (linux:fs/xfs/libxfs/xfs_dir2_sf.c:256-354, :317). isempty: linux:fs/xfs/libxfs/xfs_dir2.c:201-212.
- Wrong assumption: "an emptied block directory stays block". Its 6-byte shortform always fits.

## Block to leaf

- Condition: a block add with no room (linux:fs/xfs/libxfs/xfs_dir2_block.c:423-434).
- Bytes: a new leaf block at the leaf offset; count and stale copied from the block tail, stale entries included (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:434-537, :487-488); block leaf area freed (:505-508); magic XD2B/XDB3 to XD2D/XDD3 (:515-518); bestcount 1 (:525-528). di_size stays `dbs`.

## Leaf form: add

- Data block choice: one already holding the same hash with room, else the first with room, remembering the first hole (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:665-964, :725-751). Stale leaf slot reused (:946).
- Condition to leave leaf form: leaf header gap smaller than needbytes (8 with no stale entry, +2 for a new data block) after compaction (which runs when stale > 1 and keeps one stale) (:758-776, :1025-1056) leads to leaf_to_node then node add (:782-800).
- New data block grows the bests table (:845-882). Leaf size = header + (count - stale) * 8 + nbests * 2 + 4 (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1711-1726).

## Leaf form: remove, empty data blocks

- Condition: unused entry made, `stale++`, address null, bests updated (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1398-1545, :1463-1484). Leaf entries are not compacted on remove.
- A data block that becomes entirely empty is freed, whatever its position (:1490-1493). If it was last, bestcount is trimmed past trailing holes (:1510-1527); otherwise `bests[db] = NULLDATAOFF`, a hole (:1528-1529).
- It stays mapped only if the shrink fails with ENOSPC and the operation reserved no blocks (:1493-1500; linux:fs/xfs/libxfs/xfs_dir2.c:675-689). Reaching that is unobserved.
- Wrong assumption: "only the last data block is freed".

## Leaf to block (and on to shortform)

- Condition (linux:fs/xfs/libxfs/xfs_dir2_block.c:929-1070 xfs_dir2_leaf_to_block): trailing empty data blocks trimmed first (:971-984); di_size must then be one block; the last unused region of block 0 must hold tail + live leaf entries * 8 (:1001-1013). Tried after every leaf removal (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1541).
- Bytes: stale entries dropped, tail.stale 0 (:1033-1044), leaf block freed (:1058); then it may go straight to shortform (:1065-1069).

## Leaf to node

- Condition: see leaf add.
- Bytes: a free-index block at the free offset; bests copied, nvalid = bestcount, nused = non-hole count; LEAF1 becomes LEAFN (linux:fs/xfs/libxfs/xfs_dir2_node.c:411-492 xfs_dir2_leaf_to_node, :460-487).
- A single LEAFN block with no da node is a valid node directory; the da node appears at the first leafn split (linux:fs/xfs/libxfs/xfs_dir2_node.c:2054-2072).
- Wrong assumption: "node form always has a da node root".

## Node form: add, split, free blocks

- Data block search: free blocks from last to first, within a block from the high index down (linux:fs/xfs/libxfs/xfs_dir2_node.c:1800-1897, :1881; :1905-2009).
- A new free block is added when a data block index passes the free-block capacity `(dbs - free header) / 2` (:1687-1797, :1764, :1785).
- Splits go through xfs_da3_split (linux:fs/xfs/libxfs/xfs_da_btree.c:554, :625-630); errortag XFS_ERRTAG_DA_LEAF_SPLIT (:568).

## Node form: remove, join and free-block removal

- Leaf entry goes stale; an emptied data block is freed (linux:fs/xfs/libxfs/xfs_dir2_node.c:1270-1421, :1318, :1386-1390).
- Free index: trailing entries trimmed from nvalid, else set NULLDATAOFF; a free block with nused 0 is removed (:1188-1262, :1221-1251).
- Join candidate when live bytes < 37% of the block (:1418-1420); a block over 50% never joins (:1524-1530). A da node root with one child is replaced by the child (linux:fs/xfs/libxfs/xfs_da_btree.c:1237-1294); node blocks over 50% of entries do not join (:1336).

## Node to leaf

- Condition (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1736-1880 xfs_dir2_node_to_leaf): path depth 1 (:1757); empty trailing free blocks trimmed (:1779-1787; linux:fs/xfs/libxfs/xfs_dir2_node.c:2288-2347); one free block left (:1797); leaf size(live entries, nvalid) at most `dbs` (:1821). Tried after each node removal (linux:fs/xfs/libxfs/xfs_dir2_node.c:2136-2190).
- Bytes: stale compacted, LEAFN to LEAF1, bests copied, free block freed, then leaf_to_block is tried (linux:fs/xfs/libxfs/xfs_dir2_leaf.c:1829-1878).

## Attribute set, remove, replace: shortcut or deferred

- Condition: setname adds straight into shortform when no remote blocks are needed and the attr fork is local, or has zero extents; no intent item. Otherwise deferred (linux:fs/xfs/libxfs/xfs_attr.c:1036-1061; linux:fs/xfs/libxfs/xfs_attr.h:575-582). Remove has the same shortcut (:1065-1073).
- Replace: in place when the value length is unchanged (parent records also need the same new name length), else remove and add (linux:fs/xfs/libxfs/xfs_attr.c:1076-1117; linux:fs/xfs/libxfs/xfs_attr_leaf.c:863-894, :877-884).
- Entry: lookup gives EEXIST/ENOATTR before any change (linux:fs/xfs/libxfs/xfs_attr.c:1130-1253).

## Adding an attr fork

- Condition: first attribute on an inode without one: separate transaction, sized for the shortform header plus entry (linux:fs/xfs/libxfs/xfs_attr.c:993-1028, :1156-1163). Superblock ATTR/ATTR2 set if missing (linux:fs/xfs/libxfs/xfs_bmap.c:1025-1080, :1066-1078).
- Offset: `bytesfit(size)` or the default (linux:fs/xfs/libxfs/xfs_bmap.c:995-1018).
- Data fork effects: nothing if the data still fits; a shortform directory goes to block form; an inline symlink goes remote (linux:fs/xfs/libxfs/xfs_bmap.c:960-990).

## forkoff choice and growth (xfs_attr_shortform_bytesfit)

- Condition (linux:fs/xfs/libxfs/xfs_attr_leaf.c:706-793): bytes > LITINO gives 0 (:719); `offset = (LITINO - bytes) >> 3`; keeps the current offset if the bytes fit the current attr fork (:740); a btree data fork keeps it (:762-776); `minforkoff = roundup(max(data bytes, 52), 8) / 8`, `maxforkoff = (LITINO - 36) >> 3`; offset >= max gives max, >= min gives offset, else 0 (no room, convert) (:779-793).
- There is no attr=1 fixed-offset path in v7.3; ATTR2 is set on add and remove (linux:fs/xfs/libxfs/xfs_attr_leaf.c:800-810, :933, :1012).
- When the attr fork gets extents, a smaller data forkoff is raised to the default unless the data fork is btree or DEV (linux:fs/xfs/libxfs/xfs_bmap.c:216-228 xfs_bmap_forkoff_reset).
- Wrong assumption: "removing attributes gives the data fork its space back". The offset stays while the bytes fit.

## Shortform attributes: layout and limits

- Entry = 3 + namelen + valuelen, header 4; max name or value 255: `>= XFS_ATTR_SF_ENTSIZE_MAX` is never shortform (linux:fs/xfs/libxfs/xfs_attr_sf.h:22-28; linux:fs/xfs/libxfs/xfs_attr.c:1138-1141, :1299-1301).
- Add appends: insertion order, not hash order (linux:fs/xfs/libxfs/xfs_attr_leaf.c:901-933, :840-857; linux:fs/xfs/libxfs/xfs_attr.c:1271-1312).

## Shortform to leaf

- Condition: the shortform add returns ENOSPC (no forkoff fits, or a size limit) (linux:fs/xfs/libxfs/xfs_attr.c:351-405).
- Bytes: one leaf at attr block 0, entries re-added in hash order (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1042-1108).

## Attribute value: local or remote

- Condition: local if `round_up(3 + nlen + vlen, 4) < bs/2 + bs/4` (3072 at 4096), else remote with a 9 + nlen entry; plus 8 bytes of leaf entry (linux:fs/xfs/libxfs/xfs_attr_leaf.c:2908-2924; linux:fs/xfs/libxfs/xfs_da_format.h:792, :821-854).
- The threshold is per filesystem block, so an ACL or other large value moves at 75% of `bs`.
- Value size limit 65536 bytes (not read here: unobserved).

## Remote value blocks

- Space per block = `bs - 56` (v5) or `bs` (v4); block count rounded up (linux:fs/xfs/libxfs/xfs_attr_remote.c:47-70).
- Placed at the lowest hole of the attr fork (:467-492, :599-621); may be several extents (:629-655). Written synchronously with xfs_bwrite and not logged (:494-558, :546); v5 header rm_lsn = NULLCOMMITLSN (:282, :228). Removal invalidates and unmaps (:661-738).
- The entry is INCOMPLETE until the value is written, then the flag is cleared (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1688; linux:fs/xfs/libxfs/xfs_attr.c:620-657, :806-947).
- Wrong assumption: "the log holds the remote value".

## Attribute replace

- Condition: not done by the shortcut: new entry added INCOMPLETE, flags flipped, old removed (linux:fs/xfs/libxfs/xfs_attr.c:806-947, :869-929).
- Which of old/new survives a crash in a logged (LARP or parent) replace: unobserved.

## Leaf attributes: add, freemap, holes, compaction

- Add tries the freemap regions (needs entsize + 8 when the entry base is below firstused) (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1523-1596, :1553-1561). If none fits and no holes can make room, the leaf splits or converts (:1570); else compact and retry (:1577-1583).
- Name/value area is taken from the END of the chosen region, so the first entry sits highest (:1602-1750, :1649-1650). A region emptied to size 0 gets base 0 and sets `holes` (:1745-1747).
- Compaction rewrites the block, holes = 0, one free region (:1756-1812).

## Leaf attributes: remove

- Freed bytes coalesce with adjacent freemap regions, else replace the smallest slot if larger (linux:fs/xfs/libxfs/xfs_attr_leaf.c:2281-2427, :2330-2364); name area zeroed, entry array shifted (:2379-2387). Removing the lowest entry recomputes firstused, otherwise `holes = 1` (:2400-2413).
- So leaf attribute entries have no stale slots, unlike directory leaf entries.

## Leaf to node, split and join of attribute blocks

- Add to a full leaf converts to node (linux:fs/xfs/libxfs/xfs_attr.c:510-575, :556-561); at node form with depth 1, leaf_to_node first, else da3_split (:584-617, :1464-1508). Errortag XFS_ERRTAG_ATTR_LEAF_TO_NODE (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1328).
- Split moves half to a new block (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1461-1520). Join candidate below 37%, never above 50%, needs 25% spare after the join (:2158-2272, :2184, :2238-2246, :2424-2426).

## Attribute conversions back: node, leaf, shortform, no fork

- Node remove joins when below 37% and depth > 1, then collapses to leaf when one leaf block at offset 0 remains (linux:fs/xfs/libxfs/xfs_attr.c:1529-1565, :934-940, :771-796, :81-97).
- Leaf to shortform if all entries fit: any remote value keeps leaf; names or values of 255+ keep leaf (linux:fs/xfs/libxfs/xfs_attr.c:741-764; linux:fs/xfs/libxfs/xfs_attr_leaf.c:1114-1149).
- An empty result removes the attr fork (forkoff 0) (linux:fs/xfs/libxfs/xfs_attr_leaf.c:1145-1147, :1223-1304, :1257-1268).
- Shortform remove: with totsize 4, data fork not btree, not add/replace and **no parent-pointer feature**, the fork is removed; otherwise kept empty (linux:fs/xfs/libxfs/xfs_attr_leaf.c:955-1014, :995-1007, :940-949).
- Wrong assumption: the same removal leaves the same bytes on v4/parent=0 and on parent=1.

## LARP: logged attributes

- Condition: only on a CONFIG_XFS_DEBUG kernel with v5 and the `larp` knob (linux:fs/xfs/xfs_xattr.c:59-69 xfs_attr_want_log_assist); default false (linux:fs/xfs/xfs_globals.c:41); knob /sys/fs/xfs/debug/larp (linux:fs/xfs/xfs_sysfs.c:244-264).
- Needs reflink or rmapbt, else EOPNOTSUPP; sets the LOG_XATTRS log-incompat bit (linux:fs/xfs/xfs_xattr.c:30-56; linux:fs/xfs/libxfs/xfs_format.h:425); the op is flagged LOGGED (linux:fs/xfs/xfs_xattr.c:77-128, :99-105).
- Errortag XFS_ERRTAG_LARP fails the finish step (linux:fs/xfs/xfs_attr_item.c:491).
- Wrong assumption: setting the knob on a non-DEBUG kernel does anything.

## Attribute log items (ATTRI/ATTRD)

- Condition: an intent is created only for LOGGED operations (linux:fs/xfs/xfs_attr_item.c:408-453, :430). Without LARP, deferred attribute ops run with no ATTRI item; leaf changes are logged as buffers.
- Types 0x1246 ATTRI, 0x1247 ATTRD (linux:fs/xfs/libxfs/xfs_log_format.h:242-243); ops SET 1, REMOVE 2, REPLACE 3, PPTR_SET 4, PPTR_REMOVE 5, PPTR_REPLACE 6 (:1033-1038; linux:fs/xfs/xfs_attr_item.c:866-930).
- Bytes: format record plus name, new name, value, new value vectors (linux:fs/xfs/xfs_attr_item.c:159-190, :366-405).
- A shortcut (shortform) operation logs none. What a real log holds at a crash point: unobserved.

## Parent pointer writes

- Condition: parent-pointer feature; attr name = the dirent name in the PARENT namespace, value = 12-byte {ino, gen}; flags LOGGED|OKNOENT (linux:fs/xfs/libxfs/xfs_parent.c:149-170), so LOGGED regardless of DEBUG or larp (:161). Name rules are those of directory names (:55-69).
- Hash = dir2 hash of name XOR upper 32 XOR lower 32 bits of parent ino (:99-142).
- add = setname (:188-211), remove = removename (:214-233), rename = replacename (:236-268).
- Log items: ATTRI PPTR ops only when the operation is deferred, i.e. the child's attr fork is leaf/node, or the shortform is full. A pointer that goes in or out of a shortform fork writes no ATTRI (linux:fs/xfs/libxfs/xfs_attr.c:1044-1073).
- A long name can lower the child's forkoff, never below its data bytes (see forkoff choice). On a new file the attr area is 144 bytes on a 512-byte v5 inode.
- Wrong assumption: "every link or unlink leaves a parent-pointer intent in the log".

## Symlink: inline or remote

- Condition: target length >= 1024 gives ENAMETOOLONG (linux:fs/xfs/xfs_symlink.c:84-242, :124-125; linux:fs/xfs/libxfs/xfs_format.h:1521). Local if `pathlen <= xfs_inode_data_fork_size` (linux:fs/xfs/libxfs/xfs_symlink_remote.c:313-384, :336-343). The target is written before the parent pointer (linux:fs/xfs/xfs_symlink.c:189, :199).
- So the inline limit is 192 on a parent=1 v5 inode (attr fork already there), LITINO with no attr fork (336 v5 parent=0; 412 v4 512-byte).
- Remote: blocks = ceil(pathlen / (bs - 56)) on v5, raw on v4 (:29-35); one 56-byte header per mapped extent buffer: magic, offset, bytes, uuid, owner, blkno (:39-60, :356-381).
- Read and truncate: :238-309, :388-431. Verify: size 1..1024, no NUL (:209-234).

## Adding an attr fork to an inline symlink

- Condition: forkoff chosen by bytesfit keeps the target inline if the attribute fits beside it (offset >= minforkoff from the data bytes); else the default offset, and a target larger than `forkoff * 8` is moved to a remote block (linux:fs/xfs/libxfs/xfs_attr_leaf.c:779-793; linux:fs/xfs/libxfs/xfs_bmap.c:960-990, :967, :981-984; linux:fs/xfs/libxfs/xfs_symlink_remote.c:169-203 local_to_remote).
- With parent=1 the fork exists at creation, so this conversion needs no first setxattr.

## Not reachable by reading

- Which extents and block addresses allocation picks, log contents at a crash, ENOSPC-only paths, behaviour of older kernels: unobserved.
