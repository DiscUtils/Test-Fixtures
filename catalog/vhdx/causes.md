# Causes of damage in `vhdx`

## Write model

- Header section (identifier, two headers, two region tables), then log, BAT, metadata, blocks in any order, 1 MB aligned.
- All metadata updates except the headers go through the log: write the entry, flush, apply in place, flush (ms-vhdx 2.3). Payload is never logged. The commit point is a durable complete entry carrying the header's LogGuid.
- Headers are updated alternately: non-current copy with sequence+1, flush, then again. CRC-32C protects headers, region tables and log entries; BAT, metadata and bitmaps have none.
- A log repairs interrupted metadata updates; the second header and region table repair a lost copy. Nothing repairs the BAT or metadata once the log is retired.
- QEMU logs only BAT sectors (data flushed first); it replays only on a read-write open.

## Keys

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `vhdx-logguid-no-entry` | a | a writer sets a new non-zero LogGuid in the headers (before overwriting log space) and stops before a whole log entry is durable | headers naming the new LogGuid | a complete entry with that LogGuid | `ms-vhdx 2.2.2; ms-vhdx 2.3.3; qemu:block/vhdx-log.c:898 vhdx_log_write` |
| `qemu-create-partial` | a | qemu-img create stopped between its writes (identifier, headers, region tables, metadata, BAT, final length) | the structures already written | all later ones; file possibly shorter than the region table says | `qemu:block/vhdx.c:1928 vhdx_co_create; qemu:block/vhdx.c:2059` |
| `vhdx-log-entry-torn` | b | a sector of a log entry is lost or half written (stale data sector, sequence halves do not match, CRC wrong) | other entries, headers | that sector of the entry | `ms-vhdx 2.3.1; ms-vhdx 2.3.2` |
| `vhdx-identifier-lost` | b | the file type identifier sector reads as zeros or stale | all other structures | signature and creator | `ms-vhdx 2.2.1` |
| `vhdx-header-lost` | b | one header reads as zeros or garbage (CRC wrong) | the other header | that header | `ms-vhdx 2.2.2` |
| `vhdx-region-table-lost` | b | one of the two region tables reads as zeros or garbage (CRC wrong) | the other table | that table | `ms-vhdx 2.2.3; ms-vhdx 2.2.3.1` |
| `vhdx-metadata-sector-zeroed` | b | a sector of the metadata table or of an item reads as zeros (no checksum, no copy) | region tables, BAT, data | entries or item values | `ms-vhdx 2.6` |
| `vhdx-bat-sector-zeroed` | b | a sector of the BAT reads as zeros (no checksum, no copy) | log, other sectors | 512 entries, now NOT_PRESENT | `ms-vhdx 2.5.1.1` |
| `vhdx-bat-sector-stale` | b | a BAT sector holds an older version after the log was retired (lost write in place) | data, log emptied | the current entries | `ms-vhdx 2.3; ms-vhdx 2.5.1.1` |
| `vhdx-bitmap-block-lost` | b | a sector of a sector bitmap block of a differencing disk reads as zeros or stale | payload blocks, BAT | bits of present sectors | `ms-vhdx 2.5.1.2` |
| `data-sector-lost` | b | a payload sector reads as zeros or stale | all metadata | the data | `ms-vhdx 2.5` |
| `vhdx-shorter-than-flushed` | c | a file with a pending log is cut to less than the entry's FlushedFileOffset (copy ended early) | log entries, what precedes the cut | file length up to FlushedFileOffset | `ms-vhdx 2.3.3; qemu:block/vhdx-log.c:529 vhdx_log_flush` |
| `image-cut` | c | a copy ended early | everything before the cut | payload blocks at the end, possibly metadata or log | `qemu:block/vhdx.c:929 vhdx_check_bat_entries` |
| `vhdx-header-copies-differ` | d | header update writes the non-current header with sequence+1, flushes, then repeats; stopped between | one header new (sequence, GUIDs, LogGuid) | the other header | `ms-vhdx 2.2.2.1; qemu:block/vhdx.c:357 vhdx_update_header` |
| `qemu-header-stays-invalid` | d | QEMU updating headers of a file with one invalid copy keeps that copy invalid (from the code, not observed) | both headers' sequence advanced, the bad copy with a fresh checksum but still invalid | a repaired second header | `qemu:block/vhdx.c:374 vhdx_update_header` |
| `vhdx-region-copies-differ` | d | a writer stopped between the two region tables at creation (region table updates otherwise go through the log) | one table | the other | `ms-vhdx 2.2.3; qemu:block/vhdx.c:1811 vhdx_create_new_region_table` |
| `qemu-partial-last-block` | e | older QEMU releases (version not named by the source) created images whose last allocated block lies only partly in the file | block start and part of it | the rest of the block | `qemu:block/vhdx.c:929 vhdx_check_bat_entries` |
| `qemu-replay-new-datawriteguid` | e | QEMU opens a parent with a pending log read-write: replay changes FileWriteGuid and DataWriteGuid though disk content is only what the log held | new GUIDs in the headers, replayed metadata | any change in the child's parent_linkage | `qemu:block/vhdx-log.c:509 vhdx_log_flush; qemu:block/vhdx.c:1344 vhdx_user_visible_write` |
| `vhdx-parent-modified` | e | a parent is written after the child was made (QEMU or any writer): DataWriteGuid changes | new parent data and DataWriteGuid | the child's parent_linkage | `ms-vhdx 2.2.2; ms-vhdx 2.6.2.6.3` |

## Marked states (valid, not damage)

- A file shorter than the entry's LastFileOffset but not shorter than FlushedFileOffset (growth not yet durable): the replay extends it (ms-vhdx 2.3.3; qemu:block/vhdx-log.c:559 vhdx_log_flush).
- Non-zero LogGuid with a complete valid sequence: replay before any other I/O, in memory for a read-only open (ms-vhdx 2.3.3, note 5). Arises from a stop after the log flush and before the in-place write or the header reset (qemu:block/vhdx-log.c:1024 vhdx_log_write), including a torn newest entry after older valid ones.
- A stop during replay: LogGuid is still set and the log is replayed again (ms-vhdx 2.3.3).
- A shrink stopped after the target size is in a flushed log entry and before the file is shortened: the entry records it (ms-vhdx 2.3.1.1).
- A merge stopped after `parent_linkage2` is written and before the parent's DataWriteGuid changes: the child still matches through one of the two fields (ms-vhdx note 12, 2.6.2.6.3).

## Operations that leave nothing, or have no key

- A QEMU block allocation stopped after the file was extended or the data written and before the log entry: a longer file with unreferenced space (qemu:block/vhdx.c:1276 vhdx_allocate_block).
- A torn payload write into a FULLY_PRESENT block: payload is not logged (ms-vhdx 2.3).
- A log entry with a stale LogGuid is ignored by the GUID test (ms-vhdx note 4).
- A committed state where metadata is written in place before its log entry is durable is excluded by the order log, flush, apply, flush (ms-vhdx 2.3).
- Hyper-V operations (create, convert, resize, compact, merge): the program is closed and its write order not known; only what the specification states is used. VirtualBox writes no VHDX. qemu has no VHDX resize.

## Gaps

- Order of Hyper-V's writes, and of metadata item updates by `Set-VHD`: not known.
- QEMU log replay that fails part way on a data-sector sequence mismatch leaves earlier descriptors applied with LogGuid still set; the next replay fails too (qemu:block/vhdx-log.c:446). Falls under `vhdx-log-entry-torn`.
- A drive that ignores the flush after the log write: not separately keyed; the states are `vhdx-logguid-no-entry` and `vhdx-bat-sector-stale`.
