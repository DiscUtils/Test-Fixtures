# Trace: reader-snap (lvm2 v2_03_44 snapshot text import; linux v7.3 dm-snap persistent store)

Sources: `lvm2:` = lvm2 v2_03_44, `linux:` = linux v7.3. Outcome words: refuse (import or target load fails), warn, accept.

## check: segment chunk_size key (text import)
- `lvm2:lib/snapshot/snapshot.c:44 _snap_text_import`: `dm_config_get_uint32(sn,"chunk_size")` fails (key absent or not an unsigned integer) -> refuse, "Snapshot chunk size is missing in segment X of logical volume Y" (`snapshot.c:45`, macro `SEG_LOG_ERROR` `snapshot.c:25`, returns 0, so the VG text import fails).
- `lvm2:lib/snapshot/snapshot.c:47 _snap_text_import` calls `validate_snapshot_chunk_size`; false -> refuse, "Invalid chunk size %u for snapshot in" (`snapshot.c:48`).
- This check runs first, before the store and origin checks (`snapshot.c:44-49`).

## check: validate_snapshot_chunk_size
- `lvm2:lib/metadata/snapshot_manip.c:29 validate_snapshot_chunk_size`: true iff 8 <= n <= 1024 and `is_power_of_2(n)` (`snapshot_manip.c:31-33`). `SNAPSHOT_MIN_CHUNK_SIZE` 8 (`snapshot_manip.c:26`), `SNAPSHOT_MAX_CHUNK_SIZE` 1024 (`snapshot_manip.c:27`), in sectors (4 KiB .. 512 KiB).
- Accepted: 8, 16, 32 ... 1024. Refused: 0, 4, 12, 2048 (first above max), any non-power of two.
- Applies only to the text key. The kernel header check is different (see "kernel: header chunk_size").

## check: cow_store / merging_store keys
- `lvm2:lib/snapshot/snapshot.c:51 _snap_text_import`: `merging_store` present: value must be a string, else refuse "Merging store must be a string in" (`snapshot.c:53`); sets `merge = 1` (`snapshot.c:54`).
- `snapshot.c:57`: `cow_store` present and `cow_name` already set (merging_store present) -> refuse "Both snapshot cow and merging storage were specified in" (`snapshot.c:59`). `cow_store` not a string -> refuse "Cow store must be a string in" (`snapshot.c:62`).
- `snapshot.c:65`: neither key -> refuse "Snapshot cow storage not specified in" (`snapshot.c:66`).
- Export: `lvm2:lib/snapshot/snapshot.c:92 _snap_text_export` writes `cow_store` when `MERGING` is not set on the segment, else `merging_store` (`snapshot.c:93-95`). Keys written in order chunk_size, origin, store (`snapshot.c:89-95`).

## check: origin key
- `lvm2:lib/snapshot/snapshot.c:68 _snap_text_import`: key absent -> refuse "Snapshot origin not specified in" (`snapshot.c:69`); not a string -> refuse "Snapshot origin must be a string in" (`snapshot.c:72`).
- Export writes `origin = "<name>"` (`snapshot.c:90`).

## check: cow and origin LV lookup
- `lvm2:lib/snapshot/snapshot.c:74 _snap_text_import`: `find_lv(vg, cow_name)` null -> refuse "Unknown logical volume %s specified for snapshot cow store in" (`snapshot.c:75`). `snapshot.c:78`: origin lookup null -> refuse "... snapshot origin in" (`snapshot.c:79`). The cow lookup comes first.
- Not checked on import: origin is a plain thick LV, cow differs from origin, cow not already in use. Those are in `vg_add_snapshot` (`lvm2:lib/metadata/snapshot_manip.c:291-299`), a command path. unobserved: any later VG-level check that rejects such text.

## snapshot segment state after import (init_snapshot_seg)
- `lvm2:lib/metadata/snapshot_manip.c:195 init_snapshot_seg`: sets seg chunk_size, origin, cow (`snapshot_manip.c:198-200`); `lv_set_hidden(cow)` (`:202`); `origin->origin_count++` (`:206`); an origin that is not visible gets `VIRTUAL_ORIGIN` (`:209-210`); the snapshot LV gets `SNAPSHOT | VIRTUAL` (`:212`); `merge` -> `init_snapshot_merge` (`:213-214`).
- `lvm2:lib/metadata/snapshot_manip.c:60 init_snapshot_merge` (call at `:214`; body `snapshot_manip.c:219-225`): sets `MERGING` on the snapshot segment and on the origin, `origin->snapshot = seg` (`:222-224`). Loss of `VISIBLE_LV` on a merging snapshot LV is after line 225: unobserved (not read).
- Several snapshots of one origin: each segment calls `init_snapshot_seg`, the origin's `snapshot_segs` list grows (`snapshot_manip.c:216`); no count limit in text import.
- `lvm2:lib/metadata/snapshot_manip.c:283 vg_add_snapshot` (lvcreate path): new LV from `lv_create_empty("snapshot%d", LVM_READ|LVM_WRITE|VISIBLE_LV)` (`:301-303`), one snapshot segment, `init_snapshot_seg(..., 0)` (`:311`).

## check: target name (snapshot vs snapshot-merge)
- `lvm2:lib/snapshot/snapshot.c:28 _snap_target_name`: `MERGING` set and `laopts->no_merging` false -> `TARGET_NAME_SNAPSHOT_MERGE` ("snapshot-merge"), else `lvseg_name(seg)` ("snapshot") (`snapshot.c:32-35`). Runtime table only, nothing on disk.
- Whether a merge starts or stays pending because the origin is in use is an activation decision: unobserved (`lib/activate/dev_manager.c` not read).

## check: snapshot status percent / merge_failed
- `lvm2:lib/snapshot/snapshot.c:106 _snap_target_percent`: `s->invalid` -> `DM_PERCENT_INVALID`; `s->merge_failed` -> `LVM_PERCENT_MERGE_FAILED`; else used/total sectors; 0% when used == metadata sectors; 100% when used == total.
- Kernel: `linux:drivers/md/dm-snap.c:1150 snapshot merge_failed` set in the `shut:` branch (`dm-snap.c:1148-1150`) after `remove_single_exception_chunk` fails (`dm-snap.c:1141`), and at `dm-snap.c:1057`. Runtime state only (`merge_failed = false` at ctr `dm-snap.c:1325`); the COW is written by `persistent_commit_merge` only after a successful chunk move, so a failure leaves it as it was. Status string "Merge failed" (`dm-snap.c:2332-2333`).

## kernel: dm table chunk size argument (set_chunk_size, dm_exception_store_set_chunk_size)
- `linux:drivers/md/dm-exception-store.c:143 set_chunk_size`: argument not a decimal uint -> "Invalid chunk size" (`:148-151`); 0 -> chunk_size, mask, shift all 0, accepted as "not supplied" (`:153-156`); else `dm_exception_store_set_chunk_size`.
- `linux:drivers/md/dm-exception-store.c:161 dm_exception_store_set_chunk_size` (used for the table value and the on-disk value): not a power of two (0 included) -> "Chunk size is not a power of 2" (`:166-169`); not a multiple of the logical block size (in 512-byte units) of the cow or the origin bdev -> "Chunk size is not a multiple of device blocksize" (`:172-178`); `chunk_size > INT_MAX >> SECTOR_SHIFT` (4194303 sectors) -> "Chunk size is too high" (`:180-183`). Power-of-two values: 0x00200000 accepted, 0x00400000 refused. The lvm2 range 8..1024 is not enforced. Check order: `:166`, `:172`, `:180`.

## kernel: header chunk size default (table chunk 0)
- `linux:drivers/md/dm-snap-persistent.c:306 read_header`: store chunk_size == 0 -> `max(DM_CHUNK_SIZE_DEFAULT_SECTORS, logical_block_size(cow bdev) >> 9)` (`:318-321`; constant 32 at `:21`, 16 KiB), mask and shift set, `chunk_size_supplied = 0` (`:322-324`). With a new snapshot (magic 0) this value is written into the header (`write_header` `:393`).
- Handover destination: `linux:drivers/md/dm-snap.c:1380 snapshot_ctr`: r > 0 -> `chunk_size = 0`, return without reading metadata (`dm-snap.c:1380-1383`); the chunk size is taken at handover (`dm-snap.c:1455` region, not read further). After `read_metadata`, chunk_size still 0 -> "Chunk size not set", -EINVAL (`dm-snap.c:1395-1399`).

## kernel: header magic (new, valid, corrupt)
- Header at chunk 0 of the cow device (`chunk_io(ps, header_area, 0, READ)`, `linux:drivers/md/dm-snap-persistent.c:335`); `struct disk_header` (`:68-85`): `le32 magic` at 0, `le32 valid` at 4, `le32 version` at 8, `le32 chunk_size` (sectors) at 12; 16 bytes; rest of the chunk unused. `SNAP_MAGIC` 0x70416e53 (`:59`, bytes 53 6e 41 70), `SNAPSHOT_DISK_VERSION` 1 (`:64`), `NUM_SNAPSHOT_HDR_CHUNKS` 1 (`:66`).
- magic == 0 -> `*new_snapshot = 1`, return 0; the other header fields are not read (`:341-344`). Then `persistent_read_metadata` (`:636-649`): `write_header` (magic SNAP_MAGIC, valid = `ps->valid` (1), version 1, chunk_size = store chunk size; chunk zeroed first, `:383-396`), `current_area = 0`, `zero_disk_area(ps, 0)` writes zeros to chunk 1. A failed write returns the error.
- magic neither 0 nor SNAP_MAGIC -> `DMWARN("Invalid or corrupt snapshot")`, -ENXIO, load fails with "Failed to read snapshot metadata" (`dm-snap-persistent.c:346-350`, `dm-snap.c:1387-1389`).
- A header with magic 0 and other non-zero bytes is treated as new and overwritten (`:341`, `:637`).

## kernel: header chunk_size
- `linux:drivers/md/dm-snap-persistent.c:352 read_header`: valid, version, chunk_size read from the header (`:353-355`). Equal to the store chunk size -> return 0 (`:357-358`).
- Different: if a table size was supplied, `DMWARN("chunk size %u in device metadata overrides table chunk size of %u.")` (`:360-362`); the area buffer is freed and `dm_exception_store_set_chunk_size(store, header value)` runs the checks listed under "kernel: dm table chunk size argument"; failure -> `DMERR("invalid on-disk chunk size %u: %s.")`, error returned, load fails (`:364-373`). Success -> area reallocated (`:375`). So header chunk 0 or 12 is refused (not a power of 2); 4 or 2048 are accepted when power of two and a multiple of the device block size; 4 on a 4096-byte logical block device is refused; 0x00400000 refused, 0x00200000 accepted.
- The header value is not checked against lvm2's 8..1024.

## kernel: header version
- `linux:drivers/md/dm-snap-persistent.c:653 persistent_read_metadata`: after the new-snapshot branch, `ps->version != 1` -> `DMWARN("unable to handle snapshot disk version %d")`, -EINVAL, load fails (`:653-657`). Versions 0 and 2 both refused. It comes after the magic and chunk size handling in `read_header` and before the valid test (`:662`), so a wrong version on an invalidated header reports the version error.

## kernel: header valid (invalidated snapshot)
- `linux:drivers/md/dm-snap-persistent.c:662 persistent_read_metadata`: `!ps->valid` (valid == 0) -> returns 1 without reading any exception area (`:659-663`). Any non-zero value (1, 2, ...) counts as valid (raw le32 stored at `:353`, tested as boolean at `:662`). Initial in-memory value 1 (`persistent_ctr` `:861`).
- `linux:drivers/md/dm-snap.c:1385 snapshot_ctr`: r > 0 -> `s->valid = 0`, `DMWARN("Snapshot is marked invalid.")` (`dm-snap.c:1390-1393`); the load succeeds. Status shows "Invalid" (`dm-snap.c:2330-2331`). unobserved: I/O error paths for an invalid snapshot (`snapshot_map`, only the overflow branch read).
- Writers of valid = 0: `persistent_drop_snapshot` sets `ps->valid = 0` and calls `write_header` (`dm-snap-persistent.c:841-848`, reached from `__invalidate_snapshot`, `dm-snap.c:1627` region); `persistent_commit_exception` leaves `ps->valid = 0` when called with `valid` false or a zero or area write fails (`:706-707`, `:736`, `:743`), but that value reaches the disk only through the header write of the drop path.

## kernel: exception area layout and reading (area_location, read_exceptions, insert_exceptions)
- `linux:drivers/md/dm-snap-persistent.c:627 persistent_read_metadata`: `exceptions_per_area = (chunk_size << 9) / sizeof(struct disk_exception)` (16 bytes) = chunk_size * 32 (`:627-628`): 256 for 8-sector chunks.
- `struct disk_exception` (`:87-90`): `le64 old_chunk` at 0, `le64 new_chunk` at 8; 16 bytes.
- `linux:drivers/md/dm-snap-persistent.c:270 area_location`: area n is at chunk `1 + (epa + 1) * n` (`:272`); chunk 1 is area 0, data chunks 2 .. epa+1 follow, area 1 at epa+2.
- `linux:drivers/md/dm-snap-persistent.c:488 read_exceptions`: starts at area 0 and goes on while the last area was full (`:513`); each area read with `dm_bufio_read` (`:536`); a read error (e.g. area beyond the device) returns the error and the load fails (`:537-540`). Readahead 12 chunks (`:23`), a prefetch beyond the device is skipped (`:525-526`). After the loop `current_area--` and `skip_metadata` (`:556-558`).
- `linux:drivers/md/dm-snap-persistent.c:443 insert_exceptions`: for i in 0..epa-1 (`:456`): `new_chunk == 0` -> `current_committed = i`, area not full, stop (`:465-469`); old_chunk is not examined. Otherwise `next_free = new_chunk + 1` when `next_free <= new_chunk` (max + 1, `:474-475`), then the callback `dm_add_exception` inserts (old, new) (`:480`) with no check of range, duplicates, order or that new_chunk is a metadata chunk; a callback error stops the load (`:481-482`).
- So: entries after the first zero new_chunk in an area are ignored (`:465`); an all-zero area 0 gives zero exceptions, `current_committed = 0`, `next_free` stays 2 (`persistent_ctr` `:866`); an area with no zero new_chunk in epa entries is full and the next area is read; a slot with new_chunk 0 but old_chunk non-zero also ends the list.
- `ps->area` keeps a copy of the last non-full area (`:545-546`), used for appends and for merge.
- `skip_metadata` (`:275-282`): if `next_free % (epa + 1) == 1` then `next_free++`. If the area after a full area was not zeroed, the reader treats its stale content as entries; no check (writer zeroes it first: `persistent_commit_exception` `:734-736`).
- 56-bit limit: `dm_exception` packs `new_chunk` with a consecutive count in the top 8 bits (`linux:drivers/md/dm-exception-store.h:140 DM_CHUNK_CONSECUTIVE_BITS` 8, `:141 DM_CHUNK_NUMBER_BITS` 56); on disk the le64 is read whole. unobserved: how `dm_add_exception` (dm-snap.c, not read) treats an on-disk chunk number >= 2^56.

## kernel: full snapshot (prepare_exception, overflow, drop)
- `linux:drivers/md/dm-snap-persistent.c:673 persistent_prepare_exception`: cow device size (sectors) < `(next_free + 1) * chunk_size` -> `-ENOSPC` (`:679-681`); else `new_chunk = next_free; next_free++; skip_metadata` (`:683-690`). Smallest usable COW: header + one area + one data chunk; first data chunk is chunk 2 (`:866`).
- `linux:drivers/md/dm-snap.c:2048 snapshot_map`: no pending exception obtainable -> under the write lock: if `store->userspace_supports_overflow` (table option `PO`) and still valid -> `snapshot_overflowed = 1`, "Snapshot overflowed" (`dm-snap.c:2055-2059`), the header is not rewritten; else `__invalidate_snapshot(s, -ENOMEM)` (`:2061`), which drops the snapshot (header valid = 0 via `persistent_drop_snapshot`); the bio is killed (`:2064`). Status "Overflow" (`dm-snap.c:2334-2335`) or "Invalid" (`:2330`). unobserved: the path from `-ENOSPC` to the `!pe` branch (`__find_pending_exception`, not read).

## kernel: persistent store table options (P, PO)
- `linux:drivers/md/dm-exception-store.c:213 dm_exception_store_create`: first argument upper-cased; 'P' selects the persistent type (`:213-215`); argc < 2 -> "Insufficient exception store arguments" (`:202-205`). unobserved: the rest of the function (`:215-260`).
- `linux:drivers/md/dm-snap-persistent.c:881 persistent_ctr`: option string present: `toupper(options[0]) == 'O'` -> `userspace_supports_overflow = true`; anything else -> "Unsupported persistent store option: %s", -EINVAL (`:881-891`). Table status prints `P` or `PO` plus chunk size (`:915`). Dm table only; the on-disk header does not record it.

## kernel: snapshots of one origin (ordering, minimum chunk size)
- `linux:drivers/md/dm-snap.c:534 __insert_snapshot`: list ordered by chunk size, largest first (`:538-542`). Runtime only.
- `linux:drivers/md/dm-snap.c:846 __minimum_chunk_size`: smallest non-zero chunk size over the origin's snapshots (`:849-856`), used for the origin's `max_io_len` (`:2295`, `:2604`). Different chunk sizes per snapshot are accepted.

## kernel: merging state (persistent_prepare_merge, persistent_commit_merge)
- `linux:drivers/md/dm-snap-persistent.c:762 persistent_prepare_merge`: `current_committed == 0` -> if `current_area == 0` return 0 (finished), else `current_area--`, read that area, `current_committed = epa` (`:774-786`). The last entry `[current_committed - 1]` is read (`:788-790`); merging goes from the end backward. Run length: counts back while `old_chunk == last_old - n` and `new_chunk == last_new - n` (`:796-803`), within one area; returns the run length.
- `linux:drivers/md/dm-snap-persistent.c:808 persistent_commit_merge`: clears (old = new = 0) the last `nr_merged` entries (`:816-817`), writes the area with PREFLUSH|FUA (`:819`), `current_committed -= nr_merged` (`:823`), `next_free = area_location(current_area) + current_committed + 1` (`:835-836`). A partly merged store has zero trailing entries; an area emptied by merge stays as a zero area and the next `prepare_merge` moves back. Fully merged: header plus zero area 0 (earlier areas zeroed from the end).
- The merging store is read by the same `read_exceptions`; zero entries end each area (`:465`). unobserved: merge start (`start_merge`, `dm-snap.c:2315` region, and `dm-snap-merge` logic); the comment at `dm-snap.c:132-138` lists when merging stops.

## kernel: commit_exception (writer facts a reader depends on)
- `linux:drivers/md/dm-snap-persistent.c:696 persistent_commit_exception`: exception written to slot `current_committed++` of the in-memory area (`:711`); the area is written when no exception is pending or the area is full (`:727-743`); when the area becomes full the next area is zeroed first (`zero_disk_area`, `:734-736`), then `current_area++` and the memory area is zeroed (`:748-752`). Out-of-order commits leave holes; the reader uses max + 1 (`:474`) and detects nothing.

## check: cow LV minimum size (cow_has_min_chunks)
- `lvm2:lib/metadata/snapshot_manip.c:116 cow_has_min_chunks`: `extent_size * cow_extents >= 3 * chunk_size` (`SNAPSHOT_MIN_CHUNKS` 3, `:25`, check `:118`), else refuse "Snapshot volume cannot be smaller than 3 chunks" (`:121-125`). Command-path check (lvcreate, lvconvert), not applied by text import. The kernel enforces room per exception (`persistent_prepare_exception` `:680`).

## check: cow LV maximum size (cow_max_extents, _cow_max_size, lv_is_cow_covering_origin)
- `lvm2:lib/metadata/snapshot_manip.c:71 _cow_max_size`: origin_chunks = ceil(origin_size / chunk) (`:88`); chunks_per_metadata_area = `chunk_size << (SECTOR_SHIFT - 4)` = chunk_size * 32 (`:89`); metadata_chunks = (origin_chunks + cpma) / cpma (`:95`, one extra when origin_chunks divides evenly: terminator); n_chunks = 1 + origin_chunks + metadata_chunks (`:96`); size = (n_chunks + extra) * chunk_size (`:98`).
- `lvm2:lib/metadata/snapshot_manip.c:56 _cow_extra_chunks`: 0 when activation is on and the kernel snapshot target reports `SNAPSHOT_FEATURE_FIXED_LEAK` (`:61-66`), else `(n_chunks + 63) / 64` (`:68`). The cap depends on the running kernel.
- `lvm2:lib/metadata/snapshot_manip.c:101 cow_max_extents`: size rounded up to whole extents (`:107-108`), capped at `MAX_EXTENT_COUNT * extent_size` (`:110-111`).
- `lvm2:lib/metadata/snapshot_manip.c:133 lv_is_cow_covering_origin`: cow LV size >= `_cow_max_size` (`:134-137`).
- Command paths only (lvcreate -s, lvextend/lvresize); not enforced by import or the kernel.

## lvm2: snapshot of a snapshot, thick origin only
- No check in `_snap_text_import` (`snapshot.c:37-85`). `vg_add_snapshot` (`snapshot_manip.c:291-299`) refuses only a cow already in use and cow == origin. unobserved: lvcreate's refusal of a snapshot of a snapshot or of a non-thick origin (`tools/lvcreate.c`, `lib/metadata/lv_manip.c`, not read).

## lvm2: lvcreate -s -c chunk size
- Text export writes `seg->chunk_size` in sectors (`snapshot.c:89`): `-c 8k` -> 16, `-c 4k` -> 8, `-c 512k` -> 1024. unobserved: option parsing and the default chunk size (`tools/lvcreate.c`, not read).
