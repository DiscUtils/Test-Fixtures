# Linux UDF driver v7.3 as a writer: space, integrity, unique IDs

Source `linux` v7.3, `fs/udf/`; pointers are `linux:fs/udf/<file>:<line> <symbol>`, shortened below to `<file>:<line>`. Scope: what
a read-write mount leaves on disk. Reader checks are in `linux-space.md` and `linux-volume.md`; extent forms of files in
`linux-file.md`. Older kernels (many case builds name one) were **not** traced: every statement here is v7.3, and behaviour of an
older era is `unobserved` here. VFS code (`fs/sync.c`, `fs/super.c`, `fs/libfs.c`, writeback) is not in the pinned paths, so
anything that depends on its order is `unobserved`. Block sizes are written B.

## guard: when the volume can be written at all

- rw mount or rw remount needs an LVID; without one: "Damaged or missing LVID, forcing readonly mount", `-EACCES` (`super.c:1598-1608 udf_load_logicalvol`). A ro mount sets `RW_INCOMPAT` instead. So no rw write on a base whose integrity extent is zeroed (UDF-UNIQUE-012 base).
- `minUDFWriteRev > 0x0201`: rw gives `-EACCES` (`super.c:2268-2274`, `udf_sb.h:14`). `minUDFReadRev > 0x0260`: refused at all (`super.c:2261-2266`).
- Partition: access type read-only (1), write-once (2) or none (0); contents not `+NSR02`/`+NSR03`; no space structure at all; **a freed space table or freed space bitmap**; both unallocated table and bitmap; virtual or metadata map: each forces ro, rw gets `-EACCES` (`super.c:1060-1108 check_partition_desc`). Also the read-only flag of the mounted partition (`super.c:2292-2299`).
- Consequence: v7.3 never allocates from or frees into a freed space table or bitmap. Images from `mkudffs --space=freedbitmap|freedtable` cannot be written by it. Whether userspace `mount` then retries read-only is outside this source (`unobserved`).

## space: which structure is updated, which is left stale

- `udf_free_blocks`, `udf_prealloc_blocks`, `udf_new_block` pick the unallocated **bitmap** flag first, else the unallocated **table** (`balloc.c:662-668`, `:687-697`, `:714-723`). Flags are set only from `unallocSpaceTable` and `unallocSpaceBitmap` in the partition header (`super.c:1155-1194`).
- Updated besides it: `freeSpaceTable[partition]` of the LVID, in memory (`balloc.c:106-118 udf_add_free_space`). It lands on disk only at sync, umount or remount ro (see "LVID" below).
- Never written by allocation: `sizeTable`, the partition descriptor, the freed structures, the reserve VDS, the space bitmap descriptor's tag and CRC (only bit bytes change; `balloc.c:171-184`, `:333-341`).
- Free does not check that a block was in use: an already set bit is only debug-logged, and `freeSpaceTable` still grows by the count (`balloc.c:171-178`). A request past `partitionLength` is ignored whole (`balloc.c:653-660`).

## alloc: bitmap (`--space=unallocbitmap`, the mkudffs default)

- Layout: bit = 1 means free. Bit of partition block n is bit `n + 192` counted from the start of the descriptor (24-byte header). Bitmap block g covers bits `g*8B .. (g+1)*8B-1`; block 0 therefore describes `8B - 192` partition blocks: **3904 (B=512), 16192 (B=2048), 32576 (B=4096)**. `nr_groups = ceil((partitionLength + 192) / (8B))` (`super.c:1039-1045`).
- `udf_bitmap_new_block` (`balloc.c:261-428`): goal >= partition length becomes 0. If the goal bit is free, take it. Else the first free bit before the next multiple of 64. Else the first byte `0xFF` (8 free blocks) later in the same bitmap block, then backed up over at most 7 free bits (`:387-393`); else any free bit later in that block. Else the other groups: first pass looks for a `0xFF` byte, second pass for any free bit (`:352-378`). None: `-ENOSPC`. The chosen bit is cleared, `freeSpaceTable -= 1` (`:413-419`).
- A found bit at or past `partitionLength` ("bits following are non-compliant"): error "bitmap for partition corrupted", `-EIO`, nothing cleared (`balloc.c:399-409`). This is what the break of UDF-INV-SPACE-014 meets once the real free blocks run out (UDF-DMG-SPACE-004, at v7.3).
- Preallocation takes consecutive free bits from a given block, stops at the first used one, clamps to the partition length (`balloc.c:202-259`).
- Freeing sets bits one by one, crossing bitmap blocks (`balloc.c:120-200`).
- On load, a bitmap block is rejected (`-EFSCORRUPTED`, cached) if a tested low-numbered bit is set (`balloc.c:37-83 read_block_bitmap`); see `linux-space.md`.

## alloc: space table (`--space=unalloctable`)

- The table is one Unallocated Space Entry (USE, tag 263) held as an inode; its allocation descriptors are the free extents. ADs are short_ad or long_ad per the USE's ICB flags; other types: allocation returns nothing (`balloc.c:566-571`). mkudffs writes short_ads of type 1 (`mkudffs.md`, `## mkudffs:--space`).
- **New block** (`balloc.c:543-642 udf_table_new_block`): the extent closest to the goal (distance 0 if the goal is inside it or directly at its end) is chosen; **its first block** is taken, not the goal. The AD becomes `position+1, length-B`, same type. `freeSpaceTable -= 1`.
- **Preallocation** (`balloc.c:467-541`): only if a listed extent *starts* at the wanted block; takes from its front; the AD shrinks or is deleted.
- **Drained extent, type 0:** the remaining value is 0, so the AD is deleted (`balloc.c:628-631`); later ADs shift down and an AED left empty is freed (`inode.c:2390-2440 udf_delete_aext`, `balloc.c:636-639`).
- **Drained extent, type 1 (hypothesis from reading, `unobserved`):** `goal_elen = (etype << 30 | elen) - B` is then `0x40000000`, not 0, so `udf_new_block` rewrites a zero-length type-1 AD instead of deleting it (`balloc.c:621-631`). It is not a list terminator (the raw word is non-zero). If chosen again the subtraction would borrow into the type bits and leave a type-0 AD of a huge length, handing out a block that is not free.

## free: space table (extent types, merging, spill)

- `udf_table_free_blocks` (`balloc.c:322-465`) first adds `count` to `freeSpaceTable`, then walks the list once.
- Merge: with the first extent that **ends** at the freed start (grows it) or **starts** at the freed end+1 (moves its position down). The merged AD keeps the **listed extent's type**. After one full merge the walk stops, so a run that closes the gap between two extents leaves two adjacent ADs.
- Size cap per AD: if the sum would pass `0x3FFFFFFF`, the AD is set to `0x40000000 - B` bytes (**0x3FFFFE00 / 0x3FFFF800 / 0x3FFFF000** for B = 512/2048/4096, i.e. 2097151 / 524287 / 262143 blocks) and the remainder goes on looking.
- No neighbour: a new AD of **type 0** (recorded and allocated) is appended at the end of the list (`balloc.c:420-458`). The list is not sorted.
- **Spill** when `end_offset + 2*adsize > B`: the first block of the run being freed is taken as an Allocation Extent Descriptor, the appended extent is one block shorter and starts one later; if that empties it, nothing is appended (`balloc.c:443-458`). `freeSpaceTable` had already counted the stolen block, so it is **one too high per AED made this way** (derived from `:339` and `:449-453`).
- ADs in place before the spill (header of the USE 40 bytes, AED 24 bytes). The append stays in place while `n <= floor((B - H - 2*adsize)/adsize)`, so a block holds at most one more AD than that:

  | B | USE, short_ad: max ADs | USE, long_ad | AED, short_ad | AED, long_ad |
  |---|---|---|---|---|
  | 512 | 58 | 28 | 60 | 29 |
  | 2048 | 250 | 124 | 252 | 125 |
  | 4096 | 506 | 252 | 508 | 253 |

  "Max ADs" counts data ADs; the type-3 AD (length B) follows them in the room left over. In a list the driver filled itself
  that room always exists; only for a block another writer filled to the end does `udf_setup_indirect_aext` move the last AD into
  the new AED and overwrite it with the pointer (`inode.c:2062-2076`). Check for every B: `H + (max+1)*adsize <= B`.
- The new AED (`inode.c:1990-2090`): block zeroed first; tag 258 (`TAG_IDENT_AED`, ecma_167.h:423), descriptor version 3 if the revision >= 0x0200 else 2; `previousAllocExtLocation` = the previous USE/AED block **only with `-o nostrict`**, else 0; `lengthAllocDescs` and CRC length grow per AD (CRC covers only the 8-byte AED header when strict and revision < 0x0201: `inode.c:2108-2117` / `__udf_add_aext` `udf_update_tag` branch).
- The USE is rewritten whole by `udf_write_inode` (`inode.c:1771-1783`, `:1907-1960`): block zeroed, tag 263 with `tagLocation` = partition block, serial from the FSD, strategy 4 (4096 keeps 2 entries), file type USE (1), flags = AD type only, `lengthAllocDescs`, ADs from byte 40, `descCRCLength = 24 + lengthAllocDescs`. Other ICB tag fields the formatter had are zeroed.
- It is written only by inode writeback (the table inode is marked dirty when its in-ICB list changes); bitmap and table are therefore on disk only after writeback.

## alloc: inode, data, directory and AED blocks

- **Inode (FE/EFE):** one block, goal = the parent directory's ICB block, same partition (`ialloc.c:45-72 udf_new_inode`). With a bitmap the goal is used, so the result is the next free block found as above. Under a table: the start of the closest free extent. `-ENOSPC` fails the create.
- **Data:** goal = last allocation + 1 for sequential writes; else the end of the preceding allocated extent; else ICB block + 1 (`inode.c:790-796`, `:900-912 inode_getblk`).
- **Preallocation:** up to `UDF_DEFAULT_PREALLOC_BLOCKS` = 8 blocks as a type-1 extent after the written block (`udfdecl.h:19`, `inode.c:1025-1100 udf_prealloc_extents`). Discarded when the last writer closes, then the tail extent is cut to `i_size` (`file.c:176-190 udf_release_file`, `truncate.c:123-190`, `:62-120`). Under a forced stop before that, the preallocated blocks may be marked used on disk with a type-1 AD past EOF (on disk only if both bitmap and FE were written back: `unobserved`).
- **Directory blocks** are allocated without preallocation (`inode.c:1246-1252 udf_bread`); an in-ICB directory that outgrows its FE gets one block with goal = its own ICB block (`namei.c:133-200`). Symlink block: goal = its ICB block (`namei.c:604-626`).
- **AED of a file:** goal = the block holding the current list (`inode.c:2145-2150`), one block, not added to `i_blocks` (inode passed as NULL). Truncate frees AEDs also with NULL (`truncate.c:248`, `:283`); `udf_delete_aext` frees one with the inode, subtracting from `i_blocks` (`inode.c:2415`).

## delete, truncate: blocks freed and what stays

- Truncate shorter: the straddling extent is cut; a preallocated (type 1) extent that is cut loses all its blocks and becomes type 2; whole later extents are freed, unless type 2; emptied AEDs are freed (`truncate.c:25-58 extent_trunc`, `:197-290`).
- The order in `udf_setsize` is: zero the tail, change `i_size`, `udf_truncate_extents`; all in memory/buffers, the FE is marked dirty and written later (`inode.c:1318-1343`). So "new size on disk, extents not yet trimmed" is **not** a step the code writes by itself (UDF-VAL-EXTENT-019); only concurrent writeback could produce it (`unobserved`).
- Last link removed: at eviction `udf_setsize(0)`, then the FE is written (`sync_inode_metadata`, waiting only if the inode is sync), then its block is freed (`inode.c:134-165 udf_evict_inode`, `ialloc.c:28-31`). The freed block keeps a valid FE with size 0 and no extents; v7.3 stores `fileLinkCount` 0 for it, **also for a directory** (`nlink - 1` is used only while `i_nlink > 0`, `inode.c:1801-1810`).

## LVID: what each operation writes

Offsets in the LVID block, N = `numOfPartitions`: `recordingDateAndTime` 16 (12 bytes), `integrityType` 28 (0 open, 1 close), next extent 32, `uniqueID` 40 (8), N at 72, `lengthOfImpUse` 76, `freeSpaceTable` 80, `sizeTable` 80+4N, implementation use at 80+8N: regid 32 bytes (identSuffix at +24), `numFiles` +32, `numDirs` +36, `minUDFReadRev` +40, `minUDFWriteRev` +42, `maxUDFWriteRev` +44 (`super.c:109-123 udf_sb_lvidiu`).

- The driver updates **one block in place**: the prevailing LVID found at mount (last LVID tag in the chain). No new LVID, no terminator, no next extent is written (`super.c:1630-1690`, `:2081-2143`). CRC is recomputed over the stored `descCRCLength`, then the tag checksum (`super.c:2069-2079 udf_finalize_lvid`).
- **rw mount** (`super.c:2316`, `:2081-2109 udf_open_lvid`): identSuffix = UNIX (4), Linux (5); `integrityType` 1 -> 0; if it was not 1, it is left and the mount is flagged `INCONSISTENT`; new timestamp; written **synchronously** (`sync_dirty_buffer`, no flush/FUA in this code). Counters, free table and revisions unchanged. Happens before the root inode is read; a failed mount after it runs `udf_close_lvid` (`super.c:2338-2347`).
- **While mounted:** `freeSpaceTable`, counters and `uniqueID` change in the buffer and only set `s_lvid_dirty` (`udfdecl.h:116-125 udf_updated_lvid`); the buffer is not marked dirty by those changes.
- **sync** (`super.c:2404-2425 udf_sync_fs`): if `s_lvid_dirty`, new timestamp and CRC, buffer marked dirty (not submitted here; the block device flush does it, `unobserved` order). `integrityType` stays 0. If nothing changed, nothing is written.
- **umount** (`super.c:2387-2398 udf_put_super`, `:2111-2143 udf_close_lvid`): identSuffix again; `maxUDFWriteRev` raised to 0x0201 if lower; `minUDFReadRev` and `minUDFWriteRev` raised to `s_udfrev` if lower (`s_udfrev` starts as the on-disk `minUDFWriteRev` and becomes 0x0200 once a new inode is an EFE, `super.c:2276-2281`, `ialloc.c:52-55`); `integrityType` = 1 unless `INCONSISTENT`; timestamp; CRC; synchronous write. A ro mount writes nothing.
- **remount** (`super.c:652-688 udf_reconfigure`): filesystem synced; no LVID write if ro/rw state is unchanged; rw->ro runs close, ro->rw runs open. The `INCONSISTENT` flag survives a remount because the old flags are copied (`super.c:241-253 udf_init_options`). A ro->rw remount with `RW_INCOMPAT` gives `-EACCES`.
- An LVID that was open before the mount (integrity 0, or any value but 1) is **never closed** by Linux: after umount it keeps that value, with new timestamp, revisions, counters and free table.
- No `freeze_fs` in `super_operations` (`super.c:210-219`): a freeze alone does not close the LVID.

## counters: numFiles, numDirs

- `udf_add_fid_counter` (`namei.c:331-343`) counts **directory entries**, on success only: create, mknod, symlink, link: `numFiles +1` (`namei.c:367`, `:751`; `ln` counts each hard link); mkdir `numDirs +1` (`:468`); rmdir `numDirs -1` (`:525`); unlink `numFiles -1` (`:561`); rename over an existing target: -1 in the target's kind (`:878-883`); plain rename: no change. `O_TMPFILE` creates no entry and counts nothing (`:389-404`).
- Eviction of a deleted inode changes no counter. The values are stored as 32-bit adds on top of what the formatter wrote (mkudffs: `numDirs` 1 for the root, `numFiles` 0; `mkudffs.md`), never recounted or validated.
- They reach disk as the other LVID fields do (sync, umount).

## unique IDs

- Source: the LVID `logicalVolHeaderDesc.uniqueID`. `lvid_get_unique_id` returns the current value, then stores value+1; if the new low 32 bits are 0 it adds 16 more (`super.c:2145-2170`). No validation of the stored value (below 16, 0, or already used values are handed out as they are). No LVID (ro only): returns 0.
- Consumers: every `udf_new_inode` (file, directory, symlink, special, tmpfile), after the block allocation (`ialloc.c:70-75`); and every **hard link**, which puts a fresh ID's low 32 bits in the new FID's implementation use (`namei.c:740-744`), so that FID's value differs from the target FE's `uniqueID`.
- On disk: FE/EFE `uniqueID` = the 64-bit value; FID `icb.impUse` (bytes 2-5 of impUse) = low 32 bits (`namei.c:361-363`, `:461-463`); `..` entry = parent's low 32 bits (`namei.c:447-448`). Rename copies the whole `icb` (`namei.c` udf_rename `memcpy`, about :858).
- Wrap: stored 0x00000000FFFFFFFF: hands out 0xFFFFFFFF, stores 0x100000010. Stored 0xFFFFFFFFFFFFFFFF: hands out it, stores 16.
- Example (mkudffs counter 16): three files and a directory get 16, 17, 18, 19; counter 20 on disk after sync or umount.
- A file created on a volume not yet synced is not reflected in the stored counter (forced stop: stale counter, IDs may be handed out again).

## sync, clean umount, forced stop

| state on disk | after rw mount only | after `sync` (mounted) | after clean umount | after `fsync` of a file |
|---|---|---|---|---|
| integrityType | 0 (written synchronously) | 0 | 1 (unless INCONSISTENT) | 0 |
| freeSpaceTable, counters, uniqueID, timestamp | as before mount (timestamp new) | current | current | as at last sync/mount |
| bitmap / table | as before | current (through writeback) | current | not covered |
| file FE and its AEDs | - | current | current | current |

- `fsync` is `simple_fsync` (`file.c:208`); the driver adds the inode block and the inode's metadata buffers (`inode.c:1716-1744 udf_sync_inode_metadata`). Bitmap buffers are not among them (`balloc.c` uses `mark_buffer_dirty`), nor the LVID. So after fsync and a forced stop the file's blocks can still be marked free, and `freeSpaceTable`/`numFiles`/`uniqueID` stale.
- **Order to disk:** forced by this code only for (1) the open LVID at mount (before any change), (2) FE + metadata buffers on fsync/sync inodes, (3) the close LVID at umount. Everything else is delayed writeback in an order the source does not fix (`unobserved`): bitmap, table USE, AEDs, FEs, directory blocks and data. That the VFS syncs the filesystem before `put_super` (so the close LVID comes last) is VFS behaviour, `unobserved` here. No journal and no barrier/flush calls in `fs/udf`.
- **Forced stop:** integrityType 0; any mix of the above. A later rw mount sees 0, flags `INCONSISTENT`, does not repair or recount anything, and leaves the type 0 at umount. An LVID-open image for tests = snapshot after mount (only the LVID differs: type, timestamp, identSuffix, CRC, checksum).
- `statfs` uses `freeSpaceTable[partition]`; only if it is 0 or 0xFFFFFFFF does it count the bitmap, then the table (`super.c:2531-2580 udf_count_free`), so a stale non-zero value is shown as is.

## case build texts that v7.3 does not bear out

Facts for v7.3 only; the builds named below often specify older kernels, which were not traced. Cases were not changed or judged.

- UDF-SPACE-072/073: v7.3 refuses rw on a freed bitmap or freed table (guard above); the text says allocation uses the freed bitmap (build era v2.6.12).
- UDF-VAL-LVID-001: v7.3 increments `numFiles` for `ln` (`namei.c:751`); the text (era v5.17) says counters change only at inode allocation and freeing.
- a removed case: v7.3 writes link count 0 for a removed directory, not 0xFFFF (era v3.16).
- UDF-SPACE-002: v7.3 zeroes a new AED block and sets `previousAllocExtLocation` only with `nostrict` (era v4.4).
- UDF-VAL-LVID-008: v7.3 refuses rw on a volume with no LVID (era v5.0).
- UDF-VAL-EXTENT-019: no code-ordered on-disk cut point between new size and extent trim (above).

## users of the trace

- LVID open/close, sync, cut points: UDF-VAL-LVID-002, -095, UDF-VAL-LVID-002 -> "LVID", "sync, clean umount, forced stop".
- Counters and unique IDs: UDF-VAL-LVID-001, UDF-VAL-LVID-007, -005, -095 -> "counters", "unique IDs".
- Space table and bitmaps: UDF-SPACE-071..073, -095, -271, UDF-SPACE-002 -> "space", "alloc", "free".
- Allocation, preallocation, hole and AED forms built by writing and closing (UDF-VAL-EXTENT-001..041, -120..129, UDF-VAL-EXTENT-013): "alloc: inode, data, directory and AED blocks", "delete, truncate"; the AD forms themselves are in `linux-file.md`.
- Inode placement, directory growth (UDF-VAL-DIR-002..070) and all other `writer: linux` cases depend only on allocation near the parent and on the open/close LVID writes.
