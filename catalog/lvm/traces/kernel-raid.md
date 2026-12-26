# Writer trace: kernel-raid (dm-raid / md writers; linux v7.3 drivers/md)

Pointers are `linux:drivers/md/<file>:<line> <symbol>`. Field offsets of the dm-raid superblock (148 bytes at rmeta byte 0) and of `bitmap_super_t` (256 bytes, 4096 bytes into the rmeta) are in `reader-raid` ("dm-raid superblock layout", "md bitmap superblock") and `lvm2-raid`; they are not repeated here. All integers are little-endian unless said otherwise.

## Who writes what (lvm2 default: raid with `_rmeta_`, classic v4 bitmap, no journal, no PPL)
| Structure | Where | Writer | Present when |
|---|---|---|---|
| dm-raid superblock | rmeta byte 0, one logical block | `super_sync` via `md_update_sb` | every slot with a meta device, raid0_meta included |
| bitmap superblock + bits | rmeta byte 4096 | `bitmap_update_sb`, `__bitmap_unplug`, `bitmap_daemon_work` | not raid0, no `journal_dev` (dm-raid.c:2488) |
| r5l log | `journal_dev` from sector 0 | raid5-cache.c | only a hand-made dm table with `journal_dev` |
| PPL | md member metadata area | raid5-ppl.c | md arrays only; no dm-raid table enables it (no `ppl` / `consistency_policy` handling in dm-raid.c) |

## check: sync order (md_update_sb, the one metadata commit)
- `md_update_sb` linux:drivers/md/md.c:2794: refused while read-only (only the change flag is kept). Steps: copy `curr_resync_completed` into the `recovery_offset` of not-In_sync members during a recovery; set utime (not stored by dm-raid); advance `events`; `sync_sbs` -> `super_sync` builds each in-memory superblock; then `bitmap_ops->update_sb` (bitmap superblock page to every active member); then each non-Faulty member's superblock; wait; a failed write repeats from the bitmap step.
- Every superblock and bitmap-superblock metadata write is `REQ_PREFLUSH|REQ_FUA|REQ_SYNC|REQ_META`, to the meta device when there is one (`md_write_metadata`, md.c `md_write_metadata`; `__write_sb_page` md-bitmap.c:428).
- There is no ordering between members: a crash can leave members with different `events` (the next load takes the largest, reader-raid "super_load").
- `events`: +1 per commit. Exception: a clean/dirty-only transition (`MD_SB_CHANGE_CLEAN` without force, not degraded) that goes clean with `resync_offset` = MaxSector may **decrement** by 1, once, back to the previous clean value (md.c `md_update_sb`, `can_decrease_events`). Events is therefore not strictly monotonic.

## check: superblock values at first use, at updates, at clean stop, after a crash
**First use (new array, lvcreate).**
- A zeroed rmeta: `super_load` builds the superblock in memory only; the ctr starts the array read-only, `in_sync` 1 (dm-raid.c:3095-3260 `raid_ctr`). Nothing is on disk until the first resume, so an rmeta that was never resumed stays zero.
- `rs_setup_recovery(rs, 0)` + `rs_set_new`: `array_resync_offset` = 0 (raid6 and default), MaxSector for raid0 and for `nosync` (dm-raid.c:1694). `rs_set_new`: level, layout, chunk := the new_* values, delta_disks 0 (dm-raid.c:725).
- `raid_preresume` order: (1) `rs_update_sbs` (forced `md_update_sb`: bitmap superblock page, then dm-raid superblocks); (2) `bitmap_load`; (3) resize; (4) resync request / reshape start (dm-raid.c:4042).
- `events` of a new array: `super_init_validation` sets mddev events to 1 (stored value 0), so the first commit writes 2 (derived; unobserved on disk). With the table option `sync` no superblock is read and the first commit writes 1. A written superblock never holds 0 (LVM-RAID-052 "events 0 on a fresh array" is the zeroed, never-resumed rmeta at most).

**Per field at each update** (`super_sync` dm-raid.c:2110): magic, compat_features 1, num_devices, array_position, events, disk_recovery_offset (per member), array_resync_offset, level, layout, stripe_sectors, new_level, new_layout, new_stripe_sectors, delta_disks, reshape_position, array_sectors, data_offset, new_data_offset, sectors, incompat_features 0 are all rewritten from memory; `flags` only has bits 0x1/0x2 set or cleared (other loaded bits survive); bytes 148..sb_size are zeroed.
- `failed_devices` / extended words: the loaded words are read, a bit is ORed for every slot without data device or Faulty, and the words are stored back only when at least one such slot exists (`sb_retrieve_failed_devices`, `sb_update_failed_devices`, `super_sync`). Bit i = word i/64: word 0 at offset 24, words 1..3 at 120, 128, 136. There is no `sb_add_failed_devices` function in v7.3.
  - At load `super_init_validation` takes the freshest member's words, then zeroes the in-memory words of **all** members (dm-raid.c:2405-2420) and marks those slots Faulty; `super_validate` turns a present Faulty member into a rebuild (recovery_offset 0). So a bit persists only while the slot is still missing or failed; a returned device is rewritten with the bit clear.
  - 64-device array: word 0 can use bit 63, extended words stay 0 (LVM-RAID-154). lvm2 cannot exceed 64.

**During sync.**
- Resync (all members): `array_resync_offset` = last checkpoint. `md_do_sync` checkpoints every 5 min (`UPDATE_FREQUENCY`, md.c:9726), or after more than 1/16 of the device, or near `resync_max` (md.c:9890-9912); the personalities also call `bitmap_cond_end_sync`, every `daemon_sleep`, which sets `curr_resync_completed` and `MD_SB_CHANGE_CLEAN` (md-bitmap.c:1889).
- Recovery / rebuild: `disk_recovery_offset` of the rebuilt member = 0 at start, then the checkpoint; members In_sync hold MaxSector. `array_resync_offset` stays MaxSector (LVM-RAID-054).
- Completion (`md_finish_sync`): resync/repair sets `resync_offset` = MaxSector; recovery sets `recovery_offset` = MaxSector; interrupted: the reached position. `md_reap_sync_thread` then `spare_active` and a forced `md_update_sb`.

**Writes and idle.**
- `raid_resume` sets ro = RDWR and `in_sync` = 0 without writing (dm-raid.c:4117). `safemode_delay` is 201 ms (md.c:110, set in `md_run`); after that much write idleness `md_check_recovery` sets `in_sync` = 1 and commits. The next write sets `in_sync` = 0, raises `MD_SB_CHANGE_CLEAN|PENDING` and blocks until the commit is done (md.c:9297 `md_write_start`). The dm-raid superblock has **no clean/dirty field**: only `events` changes (and may roll back); dirtiness is carried by the bitmap bits.

**Device failure / restore.** `raid1/10/5` error handlers set `MD_SB_CHANGE_DEVS|PENDING` (e.g. raid5.c:2948); the next commit records the failed_devices bit. A second resume may revive a Faulty member whose superblock reads again: re-added with recovery_offset 0 and its bit cleared in the in-memory superblocks (dm-raid.c:3875 `attempt_restore_of_faulty_devices`).

**Clean stop.** `raid_presuspend` -> `raid_postsuspend` -> `md_stop_writes`: freeze and stop the sync thread, quiesce, `bitmap_flush`, then if `!in_sync` or any change flag: `in_sync` = 1 and forced `md_update_sb` (events +1) (md.c:7032 `__md_stop_writes`; dm-raid.c:3857). `raid_dtr` -> `md_stop` runs `__md_stop_writes` again (md.c:7100). Because resume leaves `in_sync` 0, an activate/deactivate without writes still bumps events (unless the idle path already committed). A reshape or resync in progress keeps its checkpoint; flags stay RESHAPE_ACTIVE.

**Crash.** Whatever the last commit wrote: `array_resync_offset` / `disk_recovery_offset` at the last checkpoint, `reshape_position` at the last reshape checkpoint, bitmap bits set for regions written since their last clear; members may differ by events.

## check: size fields (rs_set_dev_and_array_sectors, rs_set_rdev_sectors)
- `rs_set_dev_and_array_sectors` dm-raid.c:1643: raid1 dev = array = LV sectors; raid10 dev = len*copies/data_stripes (copies >= 2 and delta_disks >= 0 else refused), array = (stripes+delta)*(dev - reshape_sectors)/copies; raid4/5/6/0 dev = len/data_stripes, array = (stripes+delta)*(dev - reshape_sectors). Not divisible: refused.
- **Order trap:** `array_sectors` subtracts `_get_reshape_sectors` (= max(|data_offset - new_data_offset|, table data_offset)).
- `rs_set_rdev_sectors` dm-raid.c:684 writes `sectors` = mddev dev_sectors on every non-journal member; `rs_setup_reshape` adds reshape_sectors for a forward reshape (below); `md_finish_reshape` removes it. So `sectors` is the data size per device and excludes reshape space except during a forward reshape (LVM-RAID-059 and LVM-RAID-079).
- Grow: `raid_preresume` sets array/dev sectors and resizes the bitmap; `rs_setup_recovery` keeps min(resync_offset, old dev_sectors) so only the new tail resyncs (dm-raid.c:3225-3232).

## check: layout word (raid10_format_to_md_layout, raid10_copies, setup_geo)
- `raid10_copies` table argument: default 2, > raid_disks refused (dm-raid.c:1134, 1445-1457, 1501); the layout word comes from `raid10_format_to_md_layout` (dm-raid.c:600, called :1506).
- Word: bits 0-7 near copies, 8-15 far copies, bit 16 offset, bit 17 broken far sets, bit 18 far sets.
  - near (and default): `1<<8 | copies` (0x102 for 2 copies; any device count >= copies, odd counts valid, LVM-INV-SEG-048).
  - far: `copies<<8 | 1 | 0x40000` (0x40201); offset: `copies<<8 | 1 | 0x10000 | 0x40000` (0x50201). Table key `raid10_use_near_sets` drops bit 18. lvm2 emits neither far nor offset.
- `setup_geo` raid10.c:3756: far_set_size = disks when `layout>>17` is 0; disks/far_copies when 1; near*far when 2; other values refused; near or far 0 refused; chunk < page or not power of two refused.

## check: raid10 placement (__raid10_find_phys, raid10_find_phys)
- raid10.c:595: chunk c = sector >> chunk_shift; t = c*near; stripe = t / disks, dev = t % disks; if offset: stripe *= far. Device sector = stripe*chunk + offset-in-chunk. Near copy n: dev+n, wrapping to device 0 with sector + one chunk.
- Far copy f (from each near copy d): d += near, wrapped inside its far set of `far_set_size` (the last set takes the remainder `disks % far_set_size`); sector += f*`stride`. Offset layouts use a stride of one chunk; plain far a stride of dev_size/far (set in `setup_conf`/`raid10_set_array_sectors`, not read: unobserved).
- Reshape: `raid10_find_phys` raid10.c:658 uses `prev` geometry when `(sector >= reshape_progress) != reshape_backwards`, else `geo`. `setup_geo` old = layout, chunk, `raid_disks - delta_disks`; new = new_layout, new chunk, `raid_disks` (LVM-RAID-168).

## check: raid5/6 placement (raid5_compute_sector, rotating forms)
- raid5.c:2959: off = sector % chunk; c = sector / chunk; stripe = c / data_disks; d = c % data_disks; member sector = stripe*chunk + off. N = raid_disks. `previous` picks the old geometry for blocks on the not-yet-reshaped side of `reshape_position` (LVM-RAID-169). dm-raid raid4 is **level 5, layout 4 (PARITY_0)** (dm-raid.c:300), not level 4.
- ALGORITHM_ROTATING_ZERO_RESTART (8, raid6_zr, lvm2's `raid6`): P = stripe % N; Q = P+1; if P = N-1: Q = 0 and d += 1 (Q D D D P); else if d >= P: d += 2.
- ALGORITHM_ROTATING_N_RESTART (9, raid6_nr): P = N-1 - ((stripe+1) % N); same Q and d rules (stripe 0 = D .. D P Q).
- ALGORITHM_ROTATING_N_CONTINUE (10, raid6_nc): P = N-1 - (stripe % N); Q = (P+N-1) % N (Q before P); disk = (P+1+d) % N.
- All three set `ddf_layout` (changes the data order fed into the Q syndrome, raid5.c:3062-3109).
- PARITY_0: P=0,Q=1,d+=2; PARITY_N: P = data_disks, Q = data_disks+1; *_6 forms: raid5 rotation over N-1 disks, Q on disk N-1.

## check: takeover (rs_setup_takeover, rs_set_new)
- dm-raid.c `rs_setup_takeover` (after `rs_check_takeover`): raid_disks := table; to raid10 from raid0: reorder slot indexes and layout = far form (`ALGORITHM_RAID10_FAR`); from raid1: near form with copies = raid_disks; other raid10 sources refused. `resync_offset` = MaxSector; each `rebuild` slot: recovery_offset 0, resync_offset 0, and `MD_ARRAY_FIRST_USE` (a new bitmap is built); every member's new_data_offset = 0 if member 0 has a data_offset else the table data_offset.
- Then `rs_setup_recovery(MaxSector)`, `rs_set_new` (level/layout/chunk := new), superblocks updated at preresume. Takeover is instantaneous: no RESHAPE_ACTIVE on disk. A journal_dev set refuses takeover.
- `rs_setup_recovery(rs, MaxSector)` then yields MaxSector for every raid type (dm-raid.c:1694), so the resync_offset = 0 set for rebuild slots is overwritten; only the member's `recovery_offset` 0 keeps the rebuild.
- When the md level itself changes on a run array (e.g. level 4 -> 5 takeover in raid456) raid5.c:9046 rewrites level/layout to 5 / PARITY_N; dm-raid does not take this path.

## check: reshape start (rs_prepare_reshape, rs_adjust_data_offsets, rs_setup_reshape)
- `rs_prepare_reshape` dm-raid.c:2784: raid10 changing device count on near layout with a different copies number is not a reshape: slots reordered, layout rewritten in place, superblocks updated only; raid456 and raid1 with delta_disks: reshape flags set.
- `rs_adjust_data_offsets` dm-raid.c:2630 (table `data_offset`): delta<0: data_offset 0, new = option; delta>0: data_offset = option, new 0; delta=0: toggle (current 0 -> new = option; current != 0 -> data_offset = current, new 0). Needs 32 free sectors past dev_sectors else -ENOSPC. An interrupted-resync `resync_offset` is raised by data_offset.
- `rs_setup_reshape` dm-raid.c:2849 (in preresume, via `rs_start_reshape`): delta_disks := table (a layout change is dropped when delta != 0); delta>0: new members not In_sync, recovery_offset MaxSector (raid1: 0), sectors = dev_sectors, forward; delta<0: array_sectors shrunk first, backward; delta=0: backward iff member 0 data_offset is 0. Forward: `sectors` += reshape_sectors on every member.
- Then personality `check_reshape`, `start_reshape`: reshape_position = start (0 forward, end of array backward), `MD_SB_CHANGE_DEVS` (raid5.c:8750-8765, raid10.c:4505-4515), then `rs_update_sbs`: the start superblock carries flags 0x1 (+0x2 backward), new_*, delta_disks. The sync thread waits (`MD_RECOVERY_WAIT`) for the next table reload.
- `rs_reset_inconclusive_reshape` dm-raid.c:2957: a stored new_* differing from current with no active reshape is reset to current (delta 0) and written at the next commit.

## check: reshape progress and end
- Checkpoint (`reshape_request` raid5.c:6379-6663, raid10.c:4574-4720): when the next write would overrun the recorded safe position, or every 10 s: wait for in-flight stripes, `bitmap unplug`, set `reshape_position` = progress, recovery_offset of not-In_sync members (forward), `MD_SB_CHANGE_DEVS`, **wait for the superblock write**, then `reshape_safe` = it. So on disk `reshape_position` is never ahead of data that was overwritten. raid10 also commits from the write path when a write crosses the safe window (raid10.c:1365-1381).
- `reshape_position` is in array sectors.
- End: `end_reshape` sets reshape_position MaxSector (raid5.c:8772); `md_finish_sync` -> `finish_reshape`: layout, chunk := new, delta_disks 0, reshape_backwards 0 (raid5.c:8809, raid10.c:5044); for dm-raid the capacity change waits for the table reload. The next commit clears flags 0x1/0x2. data_offset moves to new_data_offset (`md_finish_reshape`, not read: unobserved).
- Removed-disk case: raid5 finish clears In_sync on the dropped slots; their removal is a later lvm2 table.

## check: bitmap superblock writes (bitmap_super_s, bitmap_update_sb)
- There is no `md_bitmap_update_sb` in v7.3; the writer is `bitmap_update_sb` md-bitmap.c:681 (LVM-RAID-067). It rewrites events, events_cleared, state (flags without WRITE_ERROR), daemon_sleep (jiffies/HZ), write_behind, sync_size (= resync_max_sectors), chunksize, nodes, sectors_reserved; it never writes magic, version, uuid. Unknown state bits read from disk are OR-ed into flags and written back (LVM-RAID-156; bits above 15 have no defined meaning).
- Called from: every `md_update_sb`, the end of `bitmap_load`, `bitmap_flush`, and the error kick (sets STALE).
- New bitmap (`__bitmap_create` md-bitmap.c:2114): if `MD_ARRAY_FIRST_USE` (new set, `sync`, takeover with rebuild) `md_bitmap_new_disk_sb` builds version 4, uuid = mddev uuid (dm-raid never assigns it: 16 zero bytes), state STALE (0x2), write_behind capped at 8191; else the on-disk sb is read (bad magic refuses). The new page reaches disk through `rs_update_sbs` before `bitmap_load` reads it back. Written daemon_sleep = 5 (default 5*HZ) and sectors_reserved 0 (dm-raid sets no `space`; unobserved).
- dm-raid uses the classic bitmap (`mddev_init` default `ID_BITMAP`, md.c:741); llbitmap (v6) is taken only if classic creation fails and the disk already says version 6 (md.c:6559 `md_bitmap_create_nosysfs`). So dm-raid never creates llbitmap.
- Table arguments: `max_write_behind` stored halved (dm-raid.c:1363); `daemon_sleep` stored as jiffies and written as value/HZ (:1373), so a value below HZ would write 0, which the reader refuses (unobserved).

## check: bitmap bits (md_bitmap_init_from_disk, __load_dirty_region_bitmap, set/clear)
- Storage (`md_bitmap_storage_alloc` md-bitmap.c:1015): bytes = ceil(chunks/8) + 256, in page-size pages; chunks = ceil(resync_max_sectors / region). Page 0 = superblock + first bits; page p at rmeta byte 4096 + p*PAGE_SIZE (LVM-RAID-155). Bit n = byte 256 + n/8 of the area, bit n%8 (little-endian; host order only with HOSTENDIAN, version 3). One area, the same content written to every active member's rmeta (`write_sb_page`); the last page is written rounded to the logical block size.
- `__load_dirty_region_bitmap` dm-raid.c:3958: not raid0, once, from preresume; `bitmap_load` (md-bitmap.c:2209) -> `md_bitmap_init_from_disk(start)`; start = resync_offset when not degraded or events_cleared = events, else 0.
  - STALE (new sb, or sb events older than the array): all bytes after the sb set to 0xff and written back (**so a new array's bitmap starts all ones**, then clears as resync passes). Otherwise bits are only read; set bits below `start` are not marked for resync.
  - journal_dev set: no on-disk bitmap, all in memory.
- Set (before the data write): `md_bitmap_file_set_bit` marks the page dirty; `__bitmap_unplug` writes dirty pages and waits **before** the member data writes are issued (raid1-10.c:164, raid5.c). 
- Clear (lazy): `bitmap_daemon_work` every `daemon_sleep` (5 s): a region's counter decays 2 -> 1 -> 0 over successive passes, then the bit is cleared and the page written (NEEDWRITE); not while a region needs resync. `events_cleared` is updated on the same pass.
- Clean stop: `bitmap_flush` runs the daemon three times then `bitmap_update_sb`: bits all zero for a synced idle array. Crash: bits set for regions written within about two or three daemon periods (and all regions not yet resynced) (LVM-RAID-073). A degraded array does not clear bits needed for the missing member (events_cleared stays behind; detail not read: unobserved).

## check: raid0 and raid0_meta writes (analyse_superblocks)
- `analyse_superblocks` dm-raid.c:2530 writes nothing to disk; `super_load` only builds in-memory superblocks for new/rebuild members. Table `sync` sets FIRST_USE and skips reading. A member with no meta device is skipped, so plain raid0 has no superblock and no bitmap (LVM-RAID-077). raid0_meta: superblock only, committed at preresume when new (LVM-RAID-076).

## check: raid5 journal writer (journal_dev, r5l meta blocks and payloads)
- Table: `journal_dev <dev>` (raid4/5/6 only; >= 4*2048 sectors) with optional `journal_mode writethrough|writeback` (dm-raid.c:1250-1301); default write-through; the mode is set after `md_start` (dm-raid.c:3275 `r5c_journal_mode_set`) and is not stored on disk. The journal device has no dm-raid superblock; no bitmap is created. lvm2 emits neither argument.
- Checksums: crc32c seeded with `uuid_checksum` = crc32c(~0, mddev uuid) (raid5-cache.c:3097); uuid is zero for dm-raid. Meta checksum is over the whole 4096-byte block with the field 0; data/parity checksums are over each 4 KiB page.
- `R5LOG_MAGIC` 0x6433c509, version 1 (md_p.h). Meta block (4096 B): magic 0:4, checksum 4:4, version 8:1, pad 9:1 and 10:2, meta_size 12:4 (bytes used), seq 16:8, position 24:8 (log sector of this block), payloads from 32. Written by `r5l_new_meta` / `r5l_submit_current_io` (raid5-cache.c:762, :700).
- Payloads (`r5l_append_payload_meta` :819): type 0:2 (0 data, 1 parity, 2 flush), flags 2:2 (written 0; DISCARD/RESHAPED/RESHAPING values not set by these paths); data/parity: size 4:4 in sectors (8, or 16 for P+Q), location 8:8 (data: array sector; parity: stripe sector), checksum[] at 16 (one u32, two for P+Q) -> 20 or 24 bytes. Flush: size 4:4 = 8 (bytes), flush_stripes[0] 8:8 (stripe sector) -> 16 bytes, write-back mode only. Data and parity pages follow the meta block in payload order.
- Write order (`r5l_log_stripe` :899): journal block and pages first, then the member writes; FUA/flush requests order behind earlier units.
- Tail (`r5l_write_super` :2530, `R5C` reclaim): sets `rdev->journal_tail` and `MD_SB_CHANGE_DEVS`; reclaim commits the superblocks, then discards the freed log (:1310, :1494). **dm-raid's `super_sync` has no journal_tail field**, so the tail is not persisted; the journal rdev is zero-initialised, so every load starts at sector 0 (`r5l_load_log` :2959).
- Load: block at the tail is accepted if magic, version, checksum and position == tail; else a new empty meta block (meta_size 32, random seq) is written at sector 0 (`r5l_recovery_create_empty_meta_block` :1757). Recovery (`r5l_recovery_log` :2461) replays, then writes an empty meta block with seq+10000 at the new head, or rewrites data-only stripes, and resets the tail.
- Clean stop: `r5l_quiesce` runs reclaim for all space; no special "clean" marker (the log simply ends after the last block). Crash: valid units remain from the tail; kernel replays them (LVM-RAID-165). Whether a wrapped dm-raid log replays correctly from sector 0 is unobserved (Phase 2).
- `R5C_JOURNAL_MODE_WRITE_BACK`: data is committed to the log before parity is written to members; on member failure or degradation write-back is switched off (`r5c_update_on_rdev_error` :3050 region).

## check: PPL writer (ppl_write_empty_header, md only)
- Requires md level 5, no bitmap, no journal (raid5-ppl.c:1317 `ppl_init_log`); area from the md v1 superblock `ppl.offset/size` (md.c:1942). Not reachable from dm-raid.
- Header 4096 B (md_p.h `ppl_header`): reserved 0:512 (0xff), signature 512:4, padding 516:4, generation 520:8, entries_count 528:4, checksum 532:4 (~crc32c(~0) of the 4096 bytes with the field 0), entries from 536, 24 B each: data_sector 0:8, pp_size 8:4, data_size 12:4, parity_disk 16:4, checksum 20:4 (~crc of partial parity). data_sector is stored in logical-block units (`>> log2(block_size/512)`, raid5-ppl.c:428 `ppl_submit_iounit`). Signature = ~crc32c(~0, array uuid) (:1394) or the value found at load.
- `ppl_write_empty_header` :1037: zeroes the whole PPL area, writes a header with 0 entries, generation 0, FUA. Each I/O unit: header then partial-parity pages (no pp for full-stripe writes); generation increments per unit (:232 `ppl_new_iounit`); multi-PPL rewinds to the start of the area when full. No write at clean stop beyond the last unit (unobserved).

## Items without a writer
- `dm-raid1.c parse_features`: reads the mirror table's `handle_errors` / `keep_log` words only; writes nothing (LVM-MIRROR-024; reader traces).
- `dm-raid.c journal_dev`, `raid10_copies`: struct field / table argument, covered in the journal and layout sections.

## Variants and lvm2 defaults
- Superblock: V190 (compat_features 1) is the only form v7.3 writes; the pre-1.9.0 form (60 bytes) is a past form (reader-raid). Feature bits written: none else.
- Bitmap: v4 classic (lvm2 default); v3 host-endian and v5 clustered are readable only; v6 llbitmap is never created by dm-raid.
- Journal, PPL: not produced by lvm2.

## Corrections to other traces
- lvm2-raid "check:write-intent bitmap superblock" and reader-raid "check: md bitmap superblock": "dm-raid's behaviour with a zero bitmap area / new-sb decision unobserved" is settled: `__bitmap_create` builds a new sb only under `MD_ARRAY_FIRST_USE` and `rs_update_sbs` writes it before the load (md-bitmap.c:2168; dm-raid.c:4042). Without that flag a zero area (bad magic) is refused; LVM-INV-RAID-012 "treated as new" holds only for new arrays. A new array's bits are all ones after first load.
- Both: "llbitmap selection by dm-raid unobserved": settled above. "mddev->uuid unobserved": zero (dm-raid.c never assigns it), so bitmap uuid is 16 zero bytes and the UUID compare is against zeros.
- lvm2-raid "dm-raid superblock": extended_failed_devices split is word i+1 = `extended_failed_devices[i]`; `sb_update_failed_devices` stores only when some slot is currently failed.
- reader-raid "super_init_validation": the failed_devices words of all members, the freshest included, are zeroed in memory (not only "the other devices'").
- reader-raid "kernel raid type table": raid4 is level 5 / layout 4 on disk (PARITY_0); md does not rewrite it to 4 (case stubs saying `level` 4 apply only to the v4.8 past form, LVM-RAID-206).
