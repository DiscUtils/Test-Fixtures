# Reader trace: btrfs check (btrfs-progs v7.3) on directories and references

Pointers are `btrfs-progs:` v7.3. All claims are read from source; nothing was run, so every verdict is what the code implies
(rules.md section 3: run 1 `check --readonly`, run 2 `--repair --force`, run 3 as run 1). Every edit is assumed to have its tree
block checksum recomputed. "Original" is the default mode; lowmem differences are under each heading where they were read.

## check: how an inconsistency reaches the exit status (original mode)

- Path: `check_fs_roots` → `check_fs_root` → `walk_down_tree` → `process_one_leaf` (check/main.c:3990, 3804, 1926, 1854), which
  fills one record per inode with one "backref" per (parent, name), then `check_inode_recs` (check/main.c:3200).
- Any record left with an error makes `[5/8] checking fs roots` fail: `errors found in fs roots`, then `found N bytes used,
  error(s) found`, exit 1. The csum, root ref and quota phases are then skipped (check/main.c:11243-11250).
- Messages: `root R inode I errors X, <words>` (check/main.c:600 `print_inode_error`), then for each backref
  `unresolved ref dir D index N namelen L name S filetype T errors E` plus `, <words>` (check/main.c:715 `print_ref_error`,
  check/main.c:3355-3375). A record with only backref errors (`errors 0`) prints only the `unresolved ref` lines.
- Original mode processes DIR_ITEM, DIR_INDEX, INODE_REF, INODE_EXTREF and INODE_ITEM. It never compares names against each
  other across directories and has no reachability or cycle walk.
- `--repair`: `check_inode_recs` first fixes backrefs (deleting bad ones, then adding missing ones) and rescans the tree when
  anything changed (check/main.c:3224-3262); then `try_repair_inode` (check/main.c:3133) acts only on: dir isize, no orphan
  item, link count, no inode item, extent holes, nbytes, inline ram bytes, mismatched dir hash, unaligned extent, imode,
  generation. Other flags (dup filename, dup dir index, odd dir item, odd file extent, invalid dir nlink) stay unless removed
  by another step.
- In a repair run, a record with only backref errors is not counted (check/main.c:3345-3353), so run 2 can exit 0 with the
  damage left. Run 3 decides.
- A log tree adds the `clear out log tree` prompt before any of this (check/main.c:11045).

## check: tree-checker rules are not applied by btrfs check

- `check` opens with `OPEN_CTREE_SKIP_LEAF_ITEM_CHECKS` (check/main.c:10793), so `check_leaf_item` returns at once
  (kernel-shared/tree-checker.c:1839). None of the dir item, inode ref, inode item or previous-inode rules that make the kernel
  refuse a leaf is applied; `check` reads the items and judges them itself. (BTRFS-INV-DIR-016 included.)
- Still checked: leaf level, strictly increasing keys, item offsets (kernel-shared/tree-checker.c:1898 `__btrfs_check_leaf`).
  A leaf that fails them stops the walk of that subvolume with EIO (check/main.c:2048). Repair of key order belongs to the tree
  area: not traced.

## check: DIR_ITEM name hash (BTRFS-CHK-DIR-013)

- `key.offset != btrfs_name_hash(name)` sets mismatch dir hash; the record is then skipped (not counted as a name)
  (check/main.c:1531). Prints `Dir items with mismatch hash:` and `name: S namelen: L wanted 0x... has 0x...`. Run 1: exit 1;
  the target shows `no dir item` and a wrong link count.
- Repair: deletes the record (check/main.c:2897 `repair_mismatch_dir_hash`, check/mode-common.c:650), resets the dir size.
  The target then has ref and index but no DIR_ITEM, which no backref branch restores; the link count fix unlinks that name
  and, with no name left, moves the inode to `lost+found` (check/main.c:2645 `repair_inode_nlinks`). Verdict fixed or problem
  left: the dir size after that second unlink is `unobserved`.
- lowmem: `... mismatch with its hash, wanted X have Y` (the two values are printed swapped); repair deletes the record
  (check/mode-lowmem.c:1603 `repair_dir_item`, 1728 `check_dir_item`). The end state is `unobserved`.

## check: DIR_ITEM or DIR_INDEX missing or different (BTRFS-INV-DIR-010)

Run 1 exits 1 in all rows (check/main.c:997 `add_inode_backref`, 2405 `repair_inode_backrefs`).

| State (other two of item, index, ref correct) | run 1 words | --repair (original) | run 3 |
|---|---|---|---|
| DIR_INDEX missing | `no dir index`, dir size wrong | adds the index at the ref's index (`repairing missing dir index item`, check/main.c:2229) | clean |
| DIR_ITEM missing | `no dir item`, `link count wrong`, dir size wrong | no branch re-adds it; link-count repair unlinks the name, and with no other name moves the file to `lost+found` (check/main.c:2569-2720) | expected clean (name moved, hypothesis) |
| DIR_INDEX index differs from ref index | `index mismatch` | deletes the index, rescans, adds it at the ref's index | clean |
| location objectid differs | each target gets `unresolved ref` lines | `unobserved` | `unobserved` |
| type differs between item and index | `filetype mismatch` | none | problem left |
| name differs in one of the two | two backrefs: one without index, one without item and ref | `unobserved` (deletes the index without a ref, then adds the missing one) | `unobserved` |

- A missing index insert that collides with an existing index offset hits `BUG_ON` (check/main.c:2262): aborted.
- lowmem: `DIR ITEM[..] ... missing|mismath` / `DIR INDEX[..] ...`; repair adds the one missing part of three, or deletes the
  remaining one when two are missing (check/mode-lowmem.c:1010 `repair_ternary_lowmem`). So a missing DIR_ITEM is restored
  there (fixed), unlike original mode.

## check: entry with no inode item (BTRFS-INV-DIR-009)

- `no inode item` on the target, `link count wrong` (check/main.c:3315-3325). Exit 1.
- Repair: when ref, index and item all exist, `create_inode_item` makes it, as a directory only if it has dir items itself,
  else a regular file sized by its extents, mode 0755 (check/main.c:2334); otherwise `repair_inode_no_item` with the type from
  the entry, `lost+found` if unnamed (check/main.c:2758). Run 3: clean if the entry type matches what is created; an emptied
  directory entry becomes a regular file and leaves `filetype mismatch` (hypothesis).
- lowmem: `INODE_ITEM[n] ... missing`; repaired by creating the item (check/mode-lowmem.c:1603).

## check: reference and name with no matching entry (BTRFS-INV-LINK-002, BTRFS-INV-LINK-002, BTRFS-INV-LINK-006)

- A ref with neither item nor index: `no dir item, no dir index` (link count may be wrong). Repair adds the pair from the ref
  (`adding missing dir index/item pair`, check/main.c:2560-2600) if the name and index are free: fixed.
- Entries with no ref: `no inode ref`; if the link count equals the number of DIR_ITEMs, repair adds the ref
  (`Added INODE_REF`, check/main.c:2455): fixed. Otherwise the index is deleted and the link count repair applies.
- Different name or parent in the ref: appears as the two states above, giving two backrefs. Result of repair `unobserved`.
- Parent is a file: that file has dir items → `odd dir item`, not repairable: problem left (check/main.c:878-890). Parent absent:
  `no inode item` for the parent; repair creates a directory and moves it to `lost+found` (hypothesis).
- lowmem: checks each ref against index and item (check/mode-lowmem.c:1120 `check_inode_ref`): same three-way repair.

## check: entry type (BTRFS-CHK-DIR-016, BTRFS-INV-DIR-007, BTRFS-VAL-DIR-007)

- The stored type, with 0x80 masked (kernel-shared/uapi/btrfs_tree.h:414), is compared with the type of the inode's mode
  (check/main.c:837 `maybe_free_inode_rec`). Any other value, including 0, 8 and 9+, or a wrong kind: `filetype mismatch`.
  Exit 1. No repair rewrites the type: problem left (run 2 may exit 0).
- Type byte with 0x80 set over the right type: clean.
- lowmem: `INODE_ITEM[n] ... mismath`; repair only rewrites an invalid imode, not the entry type (check/mode-lowmem.c:1603):
  problem left.

## check: directory size (BTRFS-INV-DIR-013, BTRFS-VAL-DIR-001)

- Expected size is the sum of the name lengths of all DIR_ITEM and DIR_INDEX records, so twice the names
  (check/main.c:1520). Wrong: `dir isize wrong`, exit 1. Repair `reset isize for dir` (check/main.c:2141): fixed.
- lowmem: `root R DIR INODE [n] size X not equal to Y`; repaired the same way (check/mode-lowmem.c:2870-2890). Orphan
  directories are not compared.

## check: link count, directory with two links (BTRFS-INV-LINK-003, BTRFS-GRD-LINK-007)

- Names are counted from DIR_ITEM records. `nlink` differing: `link count wrong`; repair unlinks all names and re-adds the
  complete ones (check/main.c:2590 `reset_nlink`): fixed. `nlink` 0 without orphan item: `no orphan item`, added: fixed.
- Directory with nlink ≥ 2: `directory has invalid nlink N` (check/main.c:951). With only one entry the link count repair also
  runs and sets 1: fixed. A real second entry with nlink 2: problem left.
- lowmem: `nlink(a) not equal to inode_refs(b)`, `DIR INODE[n] shouldn't have more than one link`; a directory whose nlink or
  ref count is not 1 gets nlink set to the ref count, so two real entries remain an error (check/mode-lowmem.c:2858-2870).

## check: duplicate names and records in one item (BTRFS-INV-DIR-011, BTRFS-DMG-DIR-017)

- Two records in one DIR_INDEX item: `dup dir index` on the directory (check/main.c:1571). Not repairable by itself: problem
  left.
- Two records of equal name in one DIR_ITEM: `dup filename` (check/main.c:1449 `check_for_dupe_filenames`); not repairable:
  problem left. The same name for the same target twice also gives `dup dir item`.
- The same name at two DIR_INDEX offsets: `dup dir index`, `index mismatch`; repair deletes an index. Which one and the end
  state are `unobserved`.
- Different names with the same hash in one DIR_ITEM: each record is judged alone; clean.
- lowmem: `inode n dup filename S` (check/mode-lowmem.c:1665).

## check: name content and length (BTRFS-GRD-DIR-015, BTRFS-INV-DIR-004, BTRFS-INV-DIR-005, BTRFS-VAL-DIR-009, BTRFS-VAL-DIR-010)

- No check of bytes: `/`, NUL, `.`, `..`, non-UTF-8, case pairs, and name_len 0 are clean when item, index, ref, hash and
  dir size agree (check/main.c:1483-1565).
- name_len > 255: the name is cut to 255. In a DIR_ITEM the hash then differs (mismatch dir hash); in DIR_INDEX or INODE_REF:
  `name too long`. Exit 1. Repair `unobserved` (the delete looks the cut name up and is not expected to find it).
- Non-zero data_len on a name entry: original mode reports nothing when the item stays consistent (the value only advances the
  walk): clean, although the kernel refuses the leaf. lowmem: `data_len shouldn't be N` is printed but sets no error bit
  (check/mode-lowmem.c:1785), so clean too.

## check: record crossing the item end (BTRFS-GRD-DIR-014, BTRFS-GRD-LINK-008, BTRFS-GRD-LINK-009)

- DIR_ITEM or INDEX: header past the end stops the loop silently; name past the end gives `name too long` on the truncated
  name (check/main.c:1505-1520). The raw name_len is added to the dir size, so `dir isize wrong` too.
- INODE_REF: same handling, `name too long` (check/main.c:1643).
- INODE_EXTREF: only name_len > 255 is flagged; no bounds test against the item size (check/main.c:1675). Outcome for a short
  item `unobserved`.

## check: location key (BTRFS-INV-DIR-008, BTRFS-INV-DIR-012)

- Type not INODE_ITEM or ROOT_ITEM (0 included): `unknown location type T in DIR_ITEM[d off]`, the entry is filed under inode
  -255 (kernel-shared/uapi/btrfs_tree.h:117, check/main.c:1545). Exit 1; repair `unobserved`.
- INODE_ITEM with non-zero offset: offset ignored: clean. lowmem searches the exact key and reports `INODE_ITEM missing`.
- Objectid with no inode (below 256 or absent): the "no inode item" case above.
- DIR_INDEX offset 0 or 1 with ref and item agreeing: no check on the value outside the root directory: clean (the kernel
  never lists it).

## check: subvolume root directory (BTRFS-VAL-LINK-001)

- `check_root_dir` (check/main.c:2092) requires an inode item, nlink 1, no DIR_ITEM naming it, and an INODE_REF `..` with
  index 0 and no dir entry. Failures: `root R inode 256 errors X`. The function stores `REF_ERR_*` bits into the inode error
  word, so the printed words are misleading (no ref at all prints `nbytes wrong`, ref of a missing kind prints `dup inode
  item`). Only isize and missing inode item are repaired; a wrong `..` name or index or a wrong nlink is a problem left.
- A missing root directory record: `root R root dir 256 not found`; repair recreates it (check/main.c:3270-3300).
- lowmem: `check_fs_first_inode` looks up the `..` ref with index 0 (check/mode-lowmem.c:5487); a wrong one is
  `root dir shouldn't have INODE REF` (check/mode-lowmem.c:1046).

## check: extended references and their hash (BTRFS-VAL-LINK-004, BTRFS-VAL-LINK-005, BTRFS-VAL-LINK-006, BTRFS-INV-LINK-006, a removed invariant (An INODE_EXTREF key offset equals crc32c ...))

- Original mode reads INODE_EXTREF records like INODE_REF (check/main.c:1675) and ignores the key offset: a mismatching hash is
  clean. Records are matched by parent and name, so valid extref names are clean.
- Parent below 256: the entry and ref pair do not match an inode directory: reported as missing entries; repair `unobserved`.
- lowmem: `check_inode_extref` passes the inode **mode** (not its type) to `find_dir_item`, which takes a u8 type
  (check/mode-lowmem.c:1312, 1318, against 1178). Read from code, every extref name is then reported as a mismatch, so
  `--mode=lowmem` is expected to fail on a valid volume with extrefs, with no repair for it (hypothesis: confirm in Phase 2).
  It also ignores the key hash, and checks that an index 0 extref is named `..`.

## check: directory cycle (BTRFS-GRD-LINK-007)

- Neither mode walks parents to the root: a directory pair entered below each other, with consistent items, refs, sizes and
  nlink, is reported clean (from the code of check/main.c:3200-3400; lowmem checks each inode alone). Hypothesis.

## check: entries under a non-directory (BTRFS-INV-DIR-015)

- DIR_ITEM or INDEX under a file or symlink: `odd dir item` (check/main.c:878-882), not repairable: problem left.
- lowmem: warning `shouldn't have DIR_INDEX`, then the entries are checked; whether it exits non-zero is `unobserved`.

## check: subvolume entries

- ROOT_ITEM locations are collected apart and judged in `[7/8] checking root refs` (check/main.c:1551, 3960-3990): `unresolved
  ref root R dir D ...` with flags. Owned by the subvolume area; not traced further.

## Corrections to the dir stubs

- BTRFS-GRD-DIR-014: `check` (both modes) does not fail on a non-zero data_len; only the kernel refuses it.
- BTRFS-INV-DIR-016 and the tree-checker-only rules: `check` applies none of them.
- a removed invariant (An INODE_EXTREF key offset equals crc32c ...): the checker accepts a mismatching extref offset.
