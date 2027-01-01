# pdisk (pdisk-10): Apple partition map on an image file

Pointers: `pdisk:<file>:line symbol`. Brackets give the stub IDs a section answers. "Field edit" means neither pdisk nor parted writes the form.
"Observed" = bytes of a run of the pinned build on a sparse 64 MiB file (2026-12-29); everything else is read from the code.

## Command loop and prompts [PARTITIONS-VAL-APM-001]
- Interactive commands on stdin: `i` init, `c` create (default type), `C` create with type, `n` rename, `t` type, `d` delete, `r` reorder, `s` map size, `p`/`P` print (map order / base order), `w` write (asks `y`), `q` quit (asks before discarding) (pdisk:pdisk.c:537 edit).
- Nothing reaches the disk before `w`; `w` with no change is refused (pdisk:pdisk.c:944 do_write_partition_map).
- `i` asks for physical block size, logical block size and device size, each with a default; size below 4 is raised to 4; a size takes a K/M/G multiplier (pdisk:partition_map.c:406 init_partition_map; partition_map.c:430 create_partition_map). Block sizes are rounded down to a multiple of 512.
- Script used: `printf 'i\n\n\n\nC\n64\n16384\ndata1\nApple_HFS\nC\n16448\n8192\ndata2\nApple_UNIX_SVR2\nc\nw\ny\nq\n' | pdisk disk.img`. The `c` after data2 answers the slice prompt that only `Apple_UNIX_SVR2` raises (pdisk:pdisk.c:664 do_update_dpme). On an empty file the first open prints "No valid block 1" and `i` goes on (observed).

## Block 0 (driver descriptor record) [PARTITIONS-VAL-APM-001, PARTITIONS-VAL-APM-007, PARTITIONS-VAL-APM-008, PARTITIONS-VAL-APM-009]
- A new block 0 is all zero except `45 52`, sbBlkSize (u16 at 2) = physical block size, sbBlkCount (u32 at 4) = device size x logical / physical; device type, id, data and driver count 0; big-endian (pdisk:partition_map.c:585 coerce_block0; partition_map.c:950 sync_device_size). pdisk cannot add drivers.
- Entry N is written at byte N x logical block size, 512 bytes long (pdisk:partition_map.c:315 write_partition_map; write_block). So physical = logical = 2048 or 4096 gives one entry per block, and physical 2048 with logical 512 gives block size 2048 with entries packed every 512 bytes (PARTITIONS-VAL-APM-007, PARTITIONS-VAL-APM-008; code-derived, `unobserved`).
- When an existing map is opened the block count is taken from block 0, not the file, unless `-c` (compute size) is given (pdisk:partition_map.c compute_device_size). A sbBlkCount smaller than the disk or 0 (PARTITIONS-VAL-APM-009) is a field edit (or an image enlarged after `w`).

## Map entries: fields [PARTITIONS-VAL-APM-001, PARTITIONS-VAL-APM-012, PARTITIONS-VAL-APM-013, PARTITIONS-VAL-APM-014]
- Big-endian, offsets in the entry: 0 `PM`, 4 map entry count, 8 start block, 12 block count, 16 name[32], 48 type[32], 80 data start, 84 data count, 88 status, 92.. boot fields, 120 processor, 136 boot args (pdisk:dpme.h struct dpme).
- pdisk sets data start 0, data count = block count; everything from 92 on is zero except the A/UX block at 136 for `Apple_UNIX_SVR2` slices a, b, g and other letters (pdisk:partition_map.c create_data; partition_map.c bzb_init_slice). So PARTITIONS-VAL-APM-012 is a field edit.
- Status: type `Apple_HFS` = 0x4000037f, any other type 0x33 (valid, allocated, readable, writable); the initial free entry 0x31 (not allocated) (pdisk:partition_map.c:765 dpme_init_flags; partition_map.c:58). So PARTITIONS-VAL-APM-014 (bits above the low byte) comes with any HFS partition; an entry with valid and allocated clear (PARTITIONS-VAL-APM-013) comes from parted (parted.md) or a field edit.
- Names and types are copied with `strncpy` over 32 bytes: a 32-character name or type fills the field with no NUL (APM-011) (pdisk:partition_map.c create_data; pdisk.c:809 do_rename_partition; pdisk.c:845 do_change_type). A name must start with a letter, `-`, `/`, `.`, `:` or be quoted; bytes are stored as typed (pdisk:io.c:284 get_string_argument).

## i: create the map, map size [PARTITIONS-VAL-APM-005, PARTITIONS-VAL-APM-006]
- `i` makes a free entry and then adds `Apple` / `Apple_partition_map` at block 1, 63 blocks (2 if the device is 128 blocks or less) (pdisk:partition_map.c:406 init_partition_map). The map partition is always larger than the entry count; blocks past the count are not written (APM-005).
- `s` resizes the map partition: larger only into contiguous free space that follows it, smaller only down to the entries in use (pdisk:partition_map.c:1304 resize_map). Do it right after `i` to get room for more than 256 entries (PARTITIONS-VAL-APM-006; `unobserved` run). "the map is not big enough" refuses an add past the map size (pdisk:partition_map.c:611 add_partition_to_map).

## c, C: create a partition [PARTITIONS-VAL-APM-002, PARTITIONS-VAL-APM-004, PARTITIONS-VAL-APM-010]
- Prompts: first block, length in blocks, name, type (`C`). `Np` as first block = start of entry N; `Np` as length = its length; K/M/G multiply (pdisk:pdisk.c:684 do_create_partition; get_base_argument; get_size_argument).
- The range must lie in one `Apple_Free` entry ("requested base and length is not within an existing free partition"); types `Apple_Free` and `Apple_partition_map` are refused; no alignment (pdisk:partition_map.c:611; pdisk.c:684).
- The new entry goes into the map where the free entry was, and the free remainder follows it; a split gives free, data, free. A partition created at the END of a free area therefore comes before the remainder in the map although it lies after it on disk (APM-004) (pdisk:partition_map.c:611; partition_map.c:1234 insert_in_disk_order).
- Entries are renumbered 1..n and every entry gets count n (pdisk:partition_map.c:825 renumber_disk_addresses).
- Block numbers are u32; above 2^31 (PARTITIONS-VAL-APM-010) use a large sparse file (`unobserved`).

## r: reorder [PARTITIONS-VAL-APM-003, PARTITIONS-VAL-APM-004]
- `r` asks partition number and new number; the entry is removed and inserted before the first entry whose old address is >= the new number (pdisk:partition_map.c:1194 move_entry_in_map; partition_map.c:1234). So `r 3 2` moves entry 3 to place 2; moving later needs one more than the target (`r 2 3` changes nothing).
- The map's own entry can be moved (`r 2 1` on the base puts data1 first and the map second, APM-003). Block ranges do not change. Observed `r 3 2`: entry 2 = data2 (16448), entry 3 = data1 (64).

## d: delete [PARTITIONS-VAL-APM-002, PARTITIONS-VAL-APM-005]
- The map entry itself cannot be deleted. The entry becomes `Extra` / `Apple_Free` (status 0x33) and merges with contiguous free neighbours; the last one also takes the space up to the disk end; count drops (pdisk:partition_map.c:969 delete_partition_from_map; combine_entry).
- On Linux builds `w` zeroes only the first byte of the block after the last entry, if inside the map (pdisk:partition_map.c:315). Observed after a delete: block 4 starts `00 4d 00 00 00 00 00 04 ...`, a stale entry with a broken signature (APM-005). A stale block still signed `PM` is a field edit (restore byte 0 to `50`).

## Forms pdisk does not write [PARTITIONS-INV-APM-001, PARTITIONS-DMG-APM-015, PARTITIONS-GRD-APM-016, PARTITIONS-GRD-APM-017, PARTITIONS-GRD-APM-018, PARTITIONS-INV-APM-011]
- Bad signature, unequal counts, huge count, block size 0 or 513, partition past the end, overlapping entries: the create path refuses or renumbers these (pdisk:partition_map.c:611, :825, :585). All field edits on the base below (PARTITIONS-GRD-APM-018 also by truncating the file).
- Reader side of pdisk itself: block 1 is searched at 512, 1024 .. up to the block 0 size; the count comes from entry 1; a later entry with bad signature or other count fails the open unless `-d` debug flag (pdisk:partition_map.c:233 read_partition_map).

## base: pdisk apm, 64 MiB, 2 data partitions [PARTITIONS-VAL-APM-001]
Script above on `truncate -s 64M disk.img`. File 67108864 bytes, 131072 blocks of 512. Observed.
- Block 0 (byte 0): `45 52 02 00 00 02 00 00`, rest of the 512 bytes zero.

| entry (byte) | count (off 4) | start (8) | blocks (12) | name (16) | type (48) | data start/count (80/84) | status (88) |
|---|---|---|---|---|---|---|---|
| 1 (512) | 4 | 1 | 63 | Apple | Apple_partition_map | 0 / 63 | 0x00000033 |
| 2 (1024) | 4 | 64 | 16384 | data1 | Apple_HFS | 0 / 16384 | 0x4000037f |
| 3 (1536) | 4 | 16448 | 8192 | data2 | Apple_UNIX_SVR2 | 0 / 8192 | 0x00000033 |
| 4 (2048) | 4 | 24640 | 106432 | Extra | Apple_Free | 0 / 106432 | 0x00000031 |

Every entry byte from 92 to 511 is zero. data1 is bytes 32768..8421375; data2 8421376..12615679. No checksums.
