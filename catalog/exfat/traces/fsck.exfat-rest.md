# Trace: fsck.exfat 1.4.5, `fsck.exfat -y <image>`, allocation, system entries, files

Pointers are `exfatprogs:<file>:<line> <symbol>` at 1.4.5. Static reading; nothing was run. Boot region, root chain and exit-code
computation are in `fsck.exfat-boot.md`; set, name and directory checks in `fsck.exfat-set.md`. **This run has no `-s`**, so
`dirty` is set only by a yes answer. "Exit 0" below means no question was answered yes; "exit 1" that one was.

## check: exit code and what a repair leaves behind without -s (all stubs below)

- See fsck-boot "exit codes of this run". Without `-s` a sound volume exits 0; a repaired one 1; an error left 4; an I/O failure 8
  (`fsck/fsck.c:2281 main`).
- Clusters cut from a chain or belonging to a deleted entry keep their bitmap bits (the bitmap is only OR-ed,
  `fsck/fsck.c:1596 write_bitmap`). There is no LOST+FOUND: the content is unreachable and the space stays used. A later run says
  nothing about such clusters.
- Prompts print as `ERROR: <path>: <message> at <offset>. <Fix|Truncate|Delete> (y/N)? y` (`fsck/repair.c:143 exfat_repair_ask`,
  `fsck/repair.c:86 ask_repair`). The verb comes from the code's prompt type, not from what is changed (`fsck/repair.c:45 problems`).
- Counting: a File set whose cluster check changed it is counted as one corrupted and one fixed, however many prompts it had
  (`fsck/fsck.c:1527 read_children`, `fsck/fsck.c:688 check_inode`). Bitmap-entry and root-chain repairs are not counted.

## check: order in which clusters are claimed (EXFAT-VAL-CHAIN-001, an unknown invariant)

- fsck builds its own bitmap: root chain first, then the bitmap's clusters, then the up-case table, then each File set as the
  directory walk meets it, directory by directory, breadth-first (`fsck/fsck.c:1688 exfat_root_dir_check`, `fsck/fsck.c:1641
  exfat_filesystem_check`). Whoever claims a cluster first keeps it.
- The bitmap and up-case claims are contiguous runs from FirstCluster; their FAT entries are not read, and they are not tested
  for overlap with each other or with the root (`fsck/fsck.c:1056 read_bitmap`, `lib/libexfat.c:187 exfat_bitmap_set_range`).

## check: fragmented, backward and contiguous chains that pass (EXFAT-VAL-CHAIN-001, EXFAT-VAL-CHAIN-002, EXFAT-VAL-CHAIN-003, EXFAT-VAL-CHAIN-004, EXFAT-VAL-CHAIN-005, EXFAT-VAL-CHAIN-007, an unknown case, an unknown case, EXFAT-VAL-BITMAP-001, an unknown case)

- A FAT chain is followed wherever it goes: any order, any FAT sector, cluster numbers are 32-bit (`fsck/fsck.c:136
  check_clus_chain`, `lib/libexfat.c:1890 exfat_get_next_clus`).
- NoFatChain: clusters FirstCluster .. +ceil(DataLength / cluster) - 1 are claimed; FAT entries, zero or stale, are never read
  (`lib/libexfat.c:1933 exfat_get_inode_next_clus`). The last heap cluster, ClusterCount+1, is accepted.
- Free clusters with old FAT links and clear bits are not looked at.
- The layouts left by a NoFatChain file converted on append and by defrag.exfat are ordinary chains (`unobserved` for those tools).
- All: no message, exit 0, nothing written but VolumeDirty set and cleared.

## check: bad cluster nobody uses (EXFAT-VAL-CHAIN-006)

- FAT FFFFFFF7h with its bit set and no owner: not visited. No message, exit 0, mark kept (`fsck/fsck.c:1596 write_bitmap`).

## check: FatEntry[0] and FatEntry[1] (EXFAT-VAL-CHAIN-008, EXFAT-INV-FAT-001)

- Only entries of heap clusters are read (`lib/libexfat.c:1890 exfat_get_next_clus`). Any values pass: no message, exit 0, unchanged.

## check: FirstCluster rules (EXFAT-GRD-CHAIN-017, an unknown invariant, EXFAT-VAL-FILE-004, EXFAT-VAL-FILE-005, EXFAT-GRD-FILE-009, an unknown invariant)

- DataLength 0 and FirstCluster 0 is accepted at once; with NoFatChain clear it is silent, exit 0 (EXFAT-VAL-FILE-004) (`fsck/fsck.c:149`).
- DataLength > 0 with FirstCluster 0, 1 or > ClusterCount+1: `ER_FILE_FIRST_CLUS`, "size 0x.., but the first cluster 0x..":
  DataLength, ValidDataLength and FirstCluster become 0 (`fsck/fsck.c:153`, `fsck/fsck.c:251`). Content lost. Exit 1.
- DataLength 0 with FirstCluster != 0, FAT chain (EXFAT-VAL-FILE-005): the same code and repair, although the specification allows the
  form. The clusters stay marked and are now owned by nothing. Exit 1.
- DataLength 0 with NoFatChain and a valid FirstCluster (EXFAT-GRD-FILE-009): that repair first, then `ER_FILE_ZERO_NOFAT` clears the
  flag. Exit 1.
- NoFatChain with DataLength 0 and FirstCluster 0 ((a dropped record)): see fsck-set "empty file with NoFatChain". Exit 1.

## check: chain too short, end marks and links out of range (EXFAT-GRD-CHAIN-010, EXFAT-DMG-CHAIN-011, an unknown invariant, EXFAT-GRD-CHAIN-014, EXFAT-GRD-CHAIN-015)

The general table is fsck-set "cluster chain of a file or directory". Per break, for a file of `need` clusters:
- End mark early: `ER_FILE_LARGER_SIZE`, "less clusters are allocated": DataLength = clusters found x cluster size,
  ValidDataLength lowered to it if larger (`fsck/fsck.c:240`). Exit 1.
- Entry 0, 1, ClusterCount+2 .. FFFFFFF6h, or FFFFFFF8h..FFFFFFFEh: `ER_FILE_INVALID_CLUS`, "broken cluster chain": the cluster
  holding the entry is kept and its entry set to FFFFFFFFh; DataLength = kept clusters x cluster size (`fsck/fsck.c:212`). If that
  cluster was the `need`th, DataLength is **rounded up** to whole clusters and ValidDataLength is left. FFFFFFF8h..FEh, which Linux
  takes as the end, is therefore changed even on a complete chain. Exit 1.
- The rest of the old chain stays marked and unreachable.

## check: bad cluster inside a chain (EXFAT-DMG-CHAIN-016)

- The cluster whose FAT entry is FFFFFFF7h is not kept: `ER_FILE_INVALID_CLUS`, "BAD cluster": cut after the previous cluster
  (`fsck/fsck.c:204`). As the first cluster: DataLength 0, FirstCluster 0. Its bit stays set. Exit 1.
- With NoFatChain the FAT is not read, so a bad mark inside a run passes, exit 0.

## check: chain longer than DataLength (EXFAT-VAL-FILE-005)

- `ER_FILE_SMALLER_SIZE`, "more clusters are allocated": FAT entry of the `need`th cluster set to FFFFFFFFh, DataLength set to
  `need` x cluster size. So a DataLength that was not a multiple **grows** to the cluster boundary; ValidDataLength is unchanged
  (`fsck/fsck.c:165`, `fsck/fsck.c:251`). The surplus FAT links and bits are left as they are. Exit 1.

## check: loops (EXFAT-GRD-CHAIN-012, EXFAT-GRD-CHAIN-013)

- A loop shorter than `need` reaches a claimed cluster: `ER_FILE_DUPLICATED_CLUS`, "cluster is already allocated for the other
  file": cut before the repeat, entry of the last kept cluster set to FFFFFFFFh (`fsck/fsck.c:178`). A loop closing after `need`
  clusters is met as "chain longer than DataLength". Exit 1; the walk always ends.
- Subdirectory chain: the same, the directory is then read at its cut size. Root chain: fsck-boot "FirstClusterOfRootDirectory
  and the root chain".

## check: cross-linked files and runs (EXFAT-DMG-CHAIN-019)

- The file walked later is cut before the first shared cluster (`ER_FILE_DUPLICATED_CLUS`); if that is its first cluster it becomes
  empty (DataLength 0, FirstCluster 0) (`fsck/fsck.c:178`). The earlier file is untouched, whichever of the two was damaged.
  A cut NoFatChain run has no FAT write. Exit 1.
- A file sharing a cluster with the root, the bitmap or the up-case table is always the one cut.

## check: NoFatChain run or DataLength past its bounds (EXFAT-GRD-CHAIN-018, EXFAT-GRD-FILE-008)

- FAT chain with a DataLength above the heap (2^63): the chain ends first, so it is lowered (EXFAT-GRD-FILE-008), as
  in "chain too short". The "greater than cluster heap" message is not reached (see fsck-set "directory size").
- A NoFatChain run has no end of its own. It claims cluster after cluster up to the first cluster already claimed (cut there,
  `ER_FILE_DUPLICATED_CLUS`) or the end of the heap. Each cluster in it that is free on disk asks `ER_FILE_INVALID_CLUS`,
  "cluster 0x.. is marked as free", answered yes, and its bit is **set** at the end (`fsck/fsck.c:189`).
- So an overlong run takes over the clusters that follow it. Files walked later that own any of them are then cut as duplicates
  (their data is lost to the damaged file). With DataLength not cut by any of this, the entry is left as it is and only the bitmap changes.
- At the heap's end the walk steps to ClusterCount+2: the bit test reads outside the heap (normally clear, so one more "marked as
  free" prompt), then the next step fails and the file is cut to the in-heap clusters (`fsck/fsck.c:189`, `lib/libexfat.c:1933`).
  fsck-set says such a run is cut "without a question"; by this reading that holds only if the padding bit is set. `unobserved`.

## check: clusters clear in the on-disk bitmap (EXFAT-DMG-BITMAP-008, EXFAT-INV-BITMAP-005, an unknown invariant)

- A file or subdirectory cluster: `ER_FILE_INVALID_CLUS`, "cluster 0x.. is marked as free", yes; the entries are unchanged, the
  bit is set by `write_bitmap`. Exit 1, nothing lost. A subdirectory is listed normally.
- Bitmap, up-case table and root clusters are claimed without any test: the clear bits are set **silently**. No message, **exit 0**,
  yet the image changes (`fsck/fsck.c:1056 read_bitmap`, `fsck/fsck.c:276 root_check_clus_chain`, `fsck/fsck.c:1596 write_bitmap`).
- The write is in 512-byte blocks, only blocks that differ, at the bitmap's FirstCluster taken as contiguous.

## check: bits set for nothing, padding bits, reserved flags, entry position (EXFAT-BITMAP-002, EXFAT-VAL-BITMAP-003, EXFAT-VAL-BITMAP-005, EXFAT-VAL-BITMAP-006, EXFAT-VAL-DIR-012, an unknown invariant, an unknown invariant)

- Bits past ClusterCount+1 in the last byte are kept (`fsck/fsck.c:1596 write_bitmap`).
- The bitmap is read and written as one run from FirstCluster, wherever that is in the heap. A contiguous multi-cluster FAT chain
  passes; zero FAT entries under it pass too ((a dropped record)) (`fsck/fsck.c:1056 read_bitmap`).
- BitmapFlags (bit 0 included, (a dropped record)) and the reserved bytes are not tested.
- The entry is found by type anywhere in the root's chain, even behind a 00h entry (`lib/exfat_dir.c:423 exfat_lookup_dentry_set`).
- All: no message, exit 0.

## check: fragmented bitmap chain (EXFAT-VAL-BITMAP-004)

- The FAT is ignored: the second and later parts are read from the clusters after FirstCluster, which hold something else
  (`fsck/fsck.c:1056 read_bitmap`). Expected: false "marked as free" prompts; a file owning one of the clusters taken for the
  bitmap is cut as a duplicate; `write_bitmap` may write bitmap bytes **over that other data**. The real later clusters are
  claimed by nothing. Exit 1 if anything was asked, else 0. `unobserved`; Phase 2 to observe.

## check: bitmap DataLength (EXFAT-VAL-BITMAP-002, EXFAT-INV-BITMAP-001)

- Any DataLength other than ceil(ClusterCount / 8), larger or shorter: `ER_DE_BITMAP`, "invalid bitmap size", "Fix" yes: the entry
  is rewritten with the needed size at once; dirty, not counted: "clean", exit 1 (`fsck/fsck.c:1056 read_bitmap`).
- Longer (EXFAT-VAL-BITMAP-002): the extra bytes are ignored; surplus FAT clusters are not touched. Extra bytes inside the last 8-byte word
  can be zeroed if that 512-byte block is rewritten.
- Shorter (EXFAT-INV-BITMAP-001): the needed size is then read from FirstCluster onwards, whatever those bytes are.

## check: bitmap FirstCluster and extent (EXFAT-GRD-BITMAP-007)

- FirstCluster 0, 1 or > ClusterCount+1: "invalid start cluster of allocate bitmap", "failed to read bitmap", no repair, exit 4
  (the summary line still says "clean"; VolumeDirty stays set) (`fsck/fsck.c:1056 read_bitmap`, `fsck/fsck.c:2235 main`).
- A run passing the last cluster: nothing is claimed for it (`lib/libexfat.c:187 exfat_bitmap_set_range` returns), with no
  message. If the read runs past the end of the image: exit 4. Otherwise the bytes read are used as the bitmap. `unobserved`.

## check: bitmap entry missing or doubled (an unknown invariant, EXFAT-INV-BITMAP-003, an unknown invariant, an unknown invariant)

- None: "failed to read bitmap", exit 4, nothing repaired, no entry is made (see fsck-boot "allocation bitmap").
- Two: the first one found is used. The second is accepted and ignored in the walk (`fsck/fsck.c:1561`): no message, exit 0, its
  clusters are not claimed (its existing bits stay).

## check: up-case tables accepted as they are (EXFAT-VAL-UPCASE-001, EXFAT-VAL-UPCASE-002, EXFAT-VAL-NAME-005, EXFAT-VAL-UPCASE-003, EXFAT-VAL-UPCASE-009, EXFAT-GRD-UPCASE-010, EXFAT-VAL-UPCASE-011)

- Tests are only: FirstCluster in the heap, size non-zero, even and at most 131072, TableChecksum over DataLength bytes
  (`fsck/fsck.c:1257 read_upcase_table`). Content is never compared with the recommended table.
- Decompression (`fsck/fsck.c:1137 decompress_upcase_table`): start from identity, stop at 65536 characters; FFFFh plus a count
  skips; a final FFFFh with no word after it is a literal; a run past FFFFh just ends; words beyond the full mapping are unused.
- So the compressed, uncompressed 128 KiB, FatFs and over-long forms, a short table (rest maps to itself), an overrunning run and
  changed first-128 mappings all pass: no message, exit 0.
- The accepted table drives NameHash and duplicate detection: a stored hash that differs under it is rewritten
  (`ER_DE_NAME_HASH`, exit 1). So a short or altered table can cause hash "repairs" on sets that are right under the standard one.

## check: up-case table of more than one cluster, fragmented (EXFAT-VAL-UPCASE-004)

- Read as contiguous from FirstCluster (`fsck/fsck.c:1319`), so the checksum fails: the table is **replaced by the recommended one**
  (below), the volume's own mappings are lost, and hashes are then judged with the default table. Exit 1.

## check: up-case entry faults and the repair (EXFAT-CHK-UPCASE-008, EXFAT-GRD-UPCASE-012, EXFAT-GRD-UPCASE-013, EXFAT-INV-UPCASE-007, EXFAT-GRD-UPCASE-015)

| Break | Message (`ER_DE_UPCASE`, "Fix" yes) |
|---|---|
| no entry | "not found upcase table entry" |
| FirstCluster outside the heap | "invalid start cluster of upcase table" |
| DataLength 0, odd, or above 131072 (2^40 included) | "invalid size of upcase table" |
| wrong TableChecksum | "corrupted upcase table" |

- Repair (`fsck/fsck.c:1180 exfat_repair_upcase_table`): a byte-exact recommended table (5836 bytes) at the entry's FirstCluster,
  or at the first cluster after a bitmap starting at cluster 2, is reused. Otherwise it is written to the first free contiguous
  run and the cluster rest zeroed. **No FAT entries are written** for it. The entry is rewritten (checksum, size, FirstCluster) in
  place; a missing one goes into the first free slot of the root (01h-7Fh or 00h), or a new root cluster if there is none.
- The old table's clusters stay marked. Counted one corrupted, one fixed; exit 1. No space or write failure: exit 4.
- A DataLength of 2^63 or more passes the maximum test as a negative number, the allocation fails and the run ends with exit 4;
  a size in range but reading past the image end also exits 4 (`fsck/fsck.c:1313`, `fsck/fsck.c:1716`). `unobserved`.

## check: two up-case entries (EXFAT-VAL-UPCASE-014)

- The first is used; the second is accepted and never read (`fsck/fsck.c:1562`). No message, exit 0; its clusters are not claimed.

## check: volume labels that pass (EXFAT-VAL-LABEL-003, EXFAT-VAL-LABEL-004, EXFAT-VAL-LABEL-005, EXFAT-VAL-LABEL-006, EXFAT-VAL-LABEL-007, EXFAT-VAL-LABEL-008, EXFAT-VAL-LABEL-009)

- The first 83h entry is read for an info line only (`lib/libexfat.c:1215 exfat_read_volume_label`; see fsck-boot "volume label at
  root check"). CharacterCount units are decoded; stale bytes and reserved bytes behind them are not looked at.
- No label, CharacterCount 0, deleted 03h and 20h entries (skipped as deleted): no message.
- All: exit 0, unchanged. A surrogate pair is decoded to UTF-8 for the info line.

## check: label faults (EXFAT-DMG-LABEL-013, EXFAT-VAL-LABEL-011, EXFAT-VAL-LABEL-012, EXFAT-DMG-LABEL-013)

- CharacterCount above 11 (EXFAT-DMG-LABEL-013, EXFAT-DMG-LABEL-013): "too long label. N" and "failed to read volume label" printed, ignored:
  not counted, no repair, exit 0 (`lib/libexfat.c:1215`, `fsck/fsck.c:1706`).
- Characters invalid in names (0000h, `/ : * ?`): not tested, exit 0.
- A second 83h entry: accepted in the root, never read. Exit 0.

## check: volume GUID entry (EXFAT-VAL-LABEL-001, EXFAT-INV-GUID-001, EXFAT-CHK-ENTRY-008, EXFAT-INV-GUID-003, EXFAT-INV-GUID-004)

- fsck accepts A0h in the root and reads nothing of it (`fsck/fsck.c:1561`): null GUID, wrong SetChecksum, second entry and
  non-zero SecondaryCount all pass, no message, exit 0.
- Each entry counts as one: entries "covered" by a non-zero SecondaryCount are still parsed as themselves.

## check: order and place of root entries (EXFAT-VAL-DIR-011, EXFAT-VAL-DIR-012)

- System entries are found by type over the whole root chain (`lib/exfat_dir.c:423 exfat_lookup_dentry_set`) and accepted in any
  position in the walk (`fsck/fsck.c:1561`). Any order, after file sets or deleted entries, or in a later cluster: exit 0.

## check: unknown primaries in the root (EXFAT-VAL-DIR-013, EXFAT-CHK-DIR-019)

- Critical (84h) or benign (A1h, A2h, vendor), ahead of the system entries or among files: each entry, and each of its
  secondaries as met, is deleted with `ER_DE_UNKNOWN` (fsck-set "entry types at top level"). Not counted: "clean", exit 1.
- System entries behind it are still found. The mount is not refused for a critical type. Clusters it named stay marked.

## check: ValidDataLength and DataLength of files that pass (EXFAT-VAL-FILE-001, EXFAT-VAL-FILE-002, EXFAT-VAL-FILE-003, EXFAT-VAL-CHAIN-003, EXFAT-VAL-CHAIN-001)

- File data is never read. ValidDataLength below DataLength (0 included) is not tested; DataLength above 4 GiB, a length that is
  or is not a multiple of the cluster size: all pass if the chain holds ceil(DataLength / cluster size) clusters
  (`fsck/fsck.c:980`, `fsck/fsck.c:136 check_clus_chain`). No message, exit 0, stale bytes untouched.

## check: ValidDataLength above DataLength (EXFAT-VAL-FILE-006, EXFAT-GRD-FILE-007)

- `ER_FILE_VALID_SIZE`, also with the top bit set (unsigned compare): ValidDataLength = DataLength (`fsck/fsck.c:980
  read_file_dentry_set`; fsck-set "ValidDataLength"). The bytes between become valid data, so stale content becomes readable. Exit 1.

## check: timestamps (EXFAT-VAL-TIME-001, EXFAT-VAL-TIME-002, EXFAT-VAL-TIME-003, EXFAT-VAL-TIME-004, EXFAT-VAL-TIME-005, EXFAT-VAL-TIME-006, EXFAT-VAL-TIME-007, EXFAT-VAL-TIME-008, EXFAT-VAL-TIME-009, EXFAT-INV-TIME-003)

- No timestamp, 10msIncrement or UtcOffset field of an existing set is read by any check in `fsck/` (`fsck/fsck.c:626
  file_calc_checksum` covers them only as bytes). Out-of-range and impossible values included: no message, exit 0, kept as stored.
- fsck writes times only for the LOST+FOUND entries of `-s`, not in this run.
