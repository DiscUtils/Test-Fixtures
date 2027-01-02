# Trace: vhd-util and libvhd (blktap v4.0.8)

Source `blktap` at commit 79774319a75a. Code reading only; nothing was run. Every "what the program would do with a crafted file" is a reading of the code, not an observation.
`U` marks what the code does not settle (`unobserved`). Offsets are file bytes unless "sector" is said.

## common: constants, structures, byte order

- Sector 512; block size fixed by libvhd at 2 MiB (shift 21); epoch is 2000-01-01; creator version written `0x00010003` (1.3); batmap version written `0x00010002` (1.2). `blktap:include/libvhd.h:71 VHD_BLOCK_SHIFT`, `blktap:include/vhd.h:92 VHD_CURRENT_VERSION`, `blktap:include/vhd.h:182 VHD_BATMAP_CURRENT_VERSION`.
- Footer: cookie, features, ff_version, data_offset, timestamp, crtr_app, crtr_ver, crtr_os, orig_size, curr_size, geometry, type, checksum, uuid, saved, hidden (tapdisk-specific), 426 reserved. All integers big-endian on disk. `blktap:include/vhd.h:50 hd_ftr`, `blktap:vhd/lib/libvhd.c:249 vhd_footer_in`.
- Header: cookie `cxsparse`, data_offset, table_offset, hdr_ver, max_bat_size, block_size, checksum, prt_uuid, prt_ts, res1, prt_name[512], 8 locator entries, res2[256]. `blktap:include/vhd.h:132 dd_hdr`.
- Batmap header (tapdisk only, 512 bytes): cookie `tdbatmap`, batmap_offset (bytes), batmap_size (sectors), version, checksum, marker, keyhash (cookie, nonce[32], hash[32]), reserved. `blktap:include/vhd.h:165 dd_batmap_hdr`.
- Footer and header checksum: one's complement of the byte sum with the checksum field zeroed. Batmap checksum: complement of the sum of `(curr_size >> 24)` rounded up to sectors (at least one) bytes; signed bytes for version 1.1, unsigned otherwise. `blktap:vhd/lib/libvhd.c:364 vhd_checksum_footer`, `blktap:vhd/lib/libvhd.c:519 vhd_checksum_batmap`.
- Sector bitmap and batmap bit order: most significant bit first. `blktap:include/libvhd.h:174 test_bit`.

## base: vhd-util create -n f -s 64

Dynamic disk, virtual size 67108864. `-s` is MiB; the size is rounded UP to a multiple of 2 MiB for both disk types. `blktap:vhd/lib/vhd-util-create.c:43 vhd_util_create`, `blktap:vhd/lib/libvhd.c:3291 __vhd_create`.

| offset | size | content |
|---|---|---|
| 0 | 512 | footer copy |
| 512 | 1024 | dynamic header |
| 1536 | 512 | BAT: 32 entries `0xFFFFFFFF`; the other 384 bytes of the sector are ZERO |
| 2048 | 512 | batmap header: batmap_offset 2560, batmap_size 1, version 0x00010002, checksum 0xFFFFFFFF, marker 0, keyhash zero |
| 2560 | 512 | batmap, all zero |
| 3072 | 512 | footer |

File length 3584. Order of writes: batmap map, batmap header, BAT, footer copy at 0, header, footer at end of file. `blktap:vhd/lib/libvhd.c:3134 vhd_create_batmap`, `blktap:vhd/lib/libvhd.c:3170 vhd_create_bat`, `blktap:vhd/lib/libvhd.c:2304 vhd_write_batmap`.

- Footer: features 2, ff_version 0x00010000, data_offset 512, timestamp now, crtr_app `tap\0`, crtr_ver 0x00010003, crtr_os 0, orig_size = curr_size = 67108864, geometry 0x03C30811 (963/8/17), type 3, saved 0, hidden 0, random uuid. `blktap:vhd/lib/libvhd.c:2851 vhd_initialize_footer`, `blktap:vhd/lib/libvhd.c:873 vhd_chs`.
- Header: data_offset all ones, table_offset 1536, version 0x00010000, max_bat_size 32, block_size 2097152, checksum 0xFFFFF457 (computed from these values, U until run), parent fields and locators zero. `blktap:vhd/lib/libvhd.c:2936 vhd_initialize_header`.
- Data alignment of a later block: the block (bitmap, 1 sector, then 4096 sectors of data) is placed so that the DATA starts on a page (8 sectors with 4 KiB pages). First block here: bitmap at sector 7, data at sector 8. `blktap:vhd/lib/libvhd.c:3693 __vhd_io_allocate_block`.
- Guards: `-n` and `-s` required, no other arguments; `-S` below `-s` refused; name of 1023 bytes or more gives ENAMETOOLONG; an existing file is truncated (O_TRUNC, O_DIRECT); on error a regular file is unlinked. `blktap:vhd/lib/libvhd.c:3291 __vhd_create`.
- `-S MiB`: BAT, batmap and header sized for that many MiB (header max_bat_size larger than needed, so BAT and batmap are longer), then curr_size and orig_size set back to the rounded `-s`. `blktap:vhd/lib/libvhd.c:3262 vhd_set_virt_size_no_write`. Refused if the size needs more than max_bat_size entries.

## base: vhd-util create -n f -s 64 -r

Fixed disk (`-r`). Data 0..67108863, written as zeros in 2 MiB steps; footer at 67108864; file length 67109376. No header, BAT, batmap or footer copy. Footer as above except type 2 and data_offset `0xFFFFFFFFFFFFFFFF`. `blktap:vhd/lib/libvhd.c:3201 vhd_initialize_fixed_disk`.
`-r` with `-S` fails: the fixed disk has max_bat_size 0, so `vhd_set_virt_size_no_write` refuses after the data is written, and the file is removed. `blktap:vhd/lib/libvhd.c:3262 vhd_set_virt_size_no_write`.

## base: vhd-util snapshot

Child from `vhd-util snapshot -n c.vhd -p p.vhd`, both in one directory, parent the 64 MiB dynamic base. `blktap:vhd/lib/vhd-util-snapshot.c:117 vhd_util_snapshot`.

| offset | size | content |
|---|---|---|
| 0 | 512 | footer copy (type 4) |
| 512 | 1024 | header |
| 1536 | 512 | BAT, 32 unused |
| 2048 | 512 | batmap header |
| 2560 | 512 | batmap, zero |
| 3072 | 512 | locator slot 0: `MacX`, `file://./p.vhd`, data_len 14 |
| 3584 | 512 | locator slot 1: `W2ku`, `.\p.vhd` UTF-16LE, data_len 14 |
| 4096 | 512 | locator slot 2: `W2ru`, the same bytes |
| 4608 | 512 | footer |

File length 5120. Locator entries: data_space = 512, in BYTES, not sectors (comment calls this MSFT compatibility); data_offset as above; slots 3..7 zero. The `W2ku` locator, defined as absolute, holds the same relative path as `W2ru`. No terminator is written; the slot is zero padded. `blktap:vhd/lib/libvhd.c:3008 vhd_write_parent_locators`, `blktap:vhd/lib/libvhd.c:1853 vhd_parent_locator_write_at`, `blktap:vhd/lib/libvhd.c:1531 vhd_w2u_encode_location`, `blktap:vhd/lib/libvhd.c:1479 vhd_macx_encode_location`.

- Relative path: from the child to the canonical parent path, starting `./` or `../`; for `W2ku`/`W2ru` a leading `./` is dropped, `.\` prefixed and `/` turned into `\` (so a parent above gives `.\..\x`). `blktap:vhd/lib/relative-path.c:167 up_nodes`. Exact result for `../` paths: U.
- Encoding is converted from ASCII: a non-ASCII parent name or relative path makes iconv fail. U.
- Header: prt_name = basename of the parent in UTF-16BE, zero filled; prt_uuid = parent footer uuid (a zero uuid is refused); prt_ts = parent file mtime minus epoch. `blktap:vhd/lib/libvhd.c:2871 vhd_initialize_header_parent_name`, `blktap:vhd/lib/libvhd.c:2936 vhd_initialize_header`.
- Child size: the parent's curr_size (orig_size too), geometry recomputed.
- Data alignment: end of headers is sector 9, so the first block has bitmap at sector 15 and data at sector 16.

Options `-n -p [-l N] [-m] [-e] [-S MiB]`:
- Without `-e`/`-m`, a parent that is a differencing disk with NO allocated block is skipped: the child links to that disk's parent, repeatedly. Size still comes from the supplied parent. `blktap:vhd/lib/vhd-util-snapshot.c:46 vhd_util_find_snapshot_target`.
- `-e` links to the supplied parent even if it is empty.
- `-m`: raw parent: prt_uuid stays zero (this zero uuid IS the raw marker), virtual size = the raw file's byte length, NOT rounded to 2 MiB or a sector (U what readers do with an odd length). `blktap:include/libvhd.h:252 vhd_parent_raw`.
- `-l N`: refused (ENOSPC) if chain depth + 1 > N; a failure to measure only prints a message and `err` then aborts. Not applied to raw parents. `blktap:vhd/lib/libvhd.c:632 vhd_chain_depth`.
- `-S`: preallocated BAT/batmap; refused if smaller than the parent.
- After creation, a keyhash with cookie 1 in the parent is copied to the child. `blktap:vhd/lib/libvhd.c:4709 vhd_set_keyhash`.

## vhd-util resize

`-n f -s MiB (-j journal | -f)`; exactly one of `-j`/`-f`. The creator application must start with `tap`, else refused. `blktap:vhd/lib/vhd-util-resize.c:1111 vhd_util_resize`, `blktap:vhd/lib/vhd-util-resize.c:1051 vhd_util_resize_check_creator`.

- `-f` (dynamic only in effect): size rounded up to 2 MiB; shrink refused; needs `size >> 21 <= max_bat_size` (made with `-S`); writes curr_size and geometry, both footers; orig_size and header unchanged; no journal. `blktap:vhd/lib/vhd-util-resize.c:1072 vhd_dynamic_grow_fast`.
- `-j`: journal holds the old metadata; an existing regular journal file is refused. During the operation the footer cookie is `v_poison` at end and at 0; commit restores `conectix`. A crash leaves a poisoned image. `blktap:vhd/lib/libvhd-journal.c:1274 vhd_journal_create`, `blktap:vhd/lib/libvhd-journal.c:1121 vhd_journal_disable_vhd`, `blktap:vhd/lib/libvhd-journal.c:1144 vhd_journal_enable_vhd`.
- Fixed shrink and grow: size is in MiB with no 2 MiB rounding; geometry and orig_size are not updated. Reading of the code: in both, the footer is written at `file length - 512`, so the final file length equals curr_size and the last 512 bytes of the virtual disk are the footer (no separate trailing footer). U; the run part must verify. `blktap:vhd/lib/vhd-util-resize.c:85 vhd_fixed_shrink`, `blktap:vhd/lib/vhd-util-resize.c:140 vhd_fixed_grow`, `blktap:vhd/lib/libvhd.c:2139 vhd_write_footer`.
- Dynamic shrink: ENOSYS ("not fully implemented"). `blktap:vhd/lib/vhd-util-resize.c:488 vhd_dynamic_shrink`.
- Dynamic grow: adds `ceil(delta / block)` entries to max_bat_size; if BAT or batmap need more sectors, data blocks are moved from the front to the end of the file (data still page aligned) and locators and batmap shifted. `blktap:vhd/lib/vhd-util-resize.c:898 vhd_dynamic_grow`, `blktap:vhd/lib/vhd-util-resize.c:693 vhd_shift_metadata`.
- New curr_size = max_bat_size(new) * block size, so with a preallocated BAT it exceeds the requested size; orig_size unchanged. A disk without a batmap returns before the footer update (curr_size stays old). Write order: header, BAT, batmap, footers. `blktap:vhd/lib/vhd-util-resize.c:793 vhd_add_bat_entries`.

## vhd-util coalesce

`-n child [-s] [-p]`; only differencing disks. Writes the child's allocated sectors into its immediate parent (found by the locators); a raw parent is written directly. The child is not changed; the parent keeps its uuid, so only its mtime now differs from the child's prt_ts. `blktap:vhd/lib/vhd-util-coalesce.c:221 vhd_util_coalesce_parent`.
- Per block: skipped if unused; if its batmap bit is set, the whole block is copied; else each run of set bitmap bits. `blktap:vhd/lib/vhd-util-coalesce.c:78 vhd_util_coalesce_block`.
- `-s`: opens the parent with sparse writes (allocation does not write zeros over the new block). `blktap:vhd/lib/libvhd.c:3693 __vhd_io_allocate_block`.
- A fixed parent gets plain offset writes. A block beyond the parent's curr_size fails with ERANGE. `blktap:vhd/lib/libvhd.c:3863 vhd_io_write`.

## vhd-util modify

`-n f [-z] [-s BYTES] [-p parent [-m]]`, applied in that order. `blktap:vhd/lib/vhd-util-modify.c:77 vhd_util_modify`.
- `-z`: dynamic only (fixed: ENOSYS); all BAT entries unused, batmap zeroed, then both footers written and the file truncated after the metadata. `blktap:vhd/lib/vhd-util-modify.c:48 vhd_util_zero_bat`.
- `-s`: a footer is written at `BYTES - 512` only; no truncate, the copy at 0 untouched, curr_size unchanged. Refused if below the current data end + 512. The old footer stays inside the file. `blktap:vhd/lib/libvhd.c:3243 vhd_set_phys_size`.
- `-p`: rewrites each existing `MacX`/`W2ku`/`W2ru` slot in place (at most its current data_space, else ENAMETOOLONG, leaving earlier slots already rewritten), then prt_name, prt_uuid (zero with `-m`), prt_ts, header. Footers untouched; slots with other codes are left stale. `blktap:vhd/lib/libvhd.c:3049 vhd_change_parent`.

## vhd-util set-field

The command name is `set`. `-n f -f hidden|marker -v 0..255`; other fields refused. `blktap:vhd/lib/vhd-util-set-field.c:44 vhd_util_set_field`.
- `hidden`: footer byte, both footers rewritten. On ENOSPC and non-zero value only the copy at 0 is written (primary and copy then differ).
- `marker`: batmap header byte; without a batmap, an extended attribute on the host file (outside the image). `blktap:vhd/lib/libvhd.c:4669 vhd_set_marker`.
- Reading of the code: `vhd_write_batmap_header` writes `sizeof(vhd_batmap_t)` rounded up = 1024 bytes of zeros plus the header, so it ZEROES the first 512 bytes of the batmap that follows the header. With any batmap bit set the stored checksum then mismatches. U. `blktap:vhd/lib/libvhd.c:2269 vhd_write_batmap_header`, `blktap:include/libvhd.h:139 vhd_batmap`.

## vhd-util repair

`-n f [-b]`. Opens (with `-b` from the copy at offset 0 only), gives a zero footer uuid a new random one, rewrites both footers (at the end of data, truncating the file there, and at 0). Repairs nothing else; no header, BAT or batmap check. `blktap:vhd/lib/vhd-util-repair.c:44 vhd_util_repair`, `blktap:vhd/lib/libvhd.c:2139 vhd_write_footer`.
It therefore restores a primary footer from the copy, and removes any data after the last allocated block. A block device keeps its length.

## batmap and keyhash: when written

- Batmap exists on dynamic/differencing disks whose crtr_app starts `tap` and version is 1.2 or more; for 1.1 only if a valid batmap header is found; never for 0.1. Sits after the BAT: header at `table_offset + padded BAT`, map after it. `blktap:vhd/lib/libvhd.c:1378 vhd_has_batmap`, `blktap:vhd/lib/libvhd.c:570 vhd_batmap_header_offset`.
- A bit is set when ALL sectors of a block's bitmap are set: libvhd writes it in `__vhd_io_dynamic_write`; tapdisk sets it on bitmap completion and writes the batmap at close. libvhd reads never use it; the writer skips bitmap updates for set blocks. `blktap:vhd/lib/libvhd.c:3758 __vhd_io_dynamic_write`, `blktap:drivers/block-vhd.c:2339 finish_bitmap_transaction`, `blktap:drivers/block-vhd.c:931 _vhd_close`.
- `vhd_write_batmap` returns 0 even when it fails. `blktap:vhd/lib/libvhd.c:2304 vhd_write_batmap`.
- Keyhash: written by `vhd-util key`, `copy` and by `snapshot` from the parent; stored in the batmap header (xattr without batmap). `blktap:vhd/lib/vhd-util-key.c:348 vhd_set_keyhash`, `blktap:vhd/lib/libvhd.c:4709 vhd_set_keyhash`.

## write order: libvhd

A write call: for an unallocated block, zeros from the current data end over gap+bitmap (and the whole block unless the whole block is being written or sparse mode), then BAT; then data; then bitmap; then batmap if the block became full; last `vhd_write_footer` (end of data, truncate, then copy at 0). The new block overwrites the old trailing footer before the new one exists. A crash in between leaves no valid primary footer. BAT points to the block before its data and bitmap are written. `blktap:vhd/lib/libvhd.c:3693 __vhd_io_allocate_block`, `blktap:vhd/lib/libvhd.c:3758 __vhd_io_dynamic_write`.

## write order: tapdisk (block-vhd)

- Strict open (read-write): the last 512 bytes of the file are overwritten with `0xC7` bytes; the footer is written again at close (also after any write). A running or crashed tapdisk leaves only the copy at 0 valid. `blktap:drivers/block-vhd.c:393 vhd_kill_footer`, `blktap:drivers/block-vhd.c:931 _vhd_close`.
- New block (default): zeros over gap+bitmap and the data writes in the same transaction; BAT sector written after the zero bitmap completes; bitmap sector after data completes; the request is acknowledged only when both BAT and bitmap are on disk. `blktap:drivers/block-vhd.c:1624 update_bat`, `blktap:drivers/block-vhd.c:2441 finish_zero_bm_write`, `blktap:drivers/block-vhd.c:2382 finish_data_transaction`.
- Preallocate mode: the whole block (gap, bitmap, data) is written as zeros first, then BAT, data, bitmap. `blktap:drivers/block-vhd.c:1662 allocate_block`.
- Consequence: after a crash, allocated blocks can have clear bitmap bits (reads as hole) and data beyond the last BAT entry may exist. Crash outcomes: U.

## reader: libvhd open and footer search

`vhd_open` `blktap:vhd/lib/libvhd.c:2695 vhd_open`; footer search `blktap:vhd/lib/libvhd.c:1109 vhd_read_footer`:
1. Footer at `length - 512`; if it fails with EINVAL (bad cookie or checksum, or an unaligned read under O_DIRECT), 2. a 511-byte footer, only if `(length - 511) % 512 == 0`, read at `length - 511` (`blktap:vhd/lib/libvhd.c:998 vhd_read_short_footer_impl`); if EINVAL, 3. the copy at offset 0. Any other error stops the search. With `VHD_OPEN_USE_BKP_FOOTER` only step 3. No strictness: the copy is used even by writers.
- Validation is cookie (`conectix` or `v_poison`) and checksum ONLY. Not checked: type, features, ff_version, data_offset, sizes, geometry, uuid, saved. Checksum exception: hidden set, creator `tap`, version 0.1 or 1.1, checksum correct with hidden zeroed. `blktap:vhd/lib/libvhd.c:383 vhd_validate_footer_impl`.
- A `v_poison` footer refuses the open unless `VHD_OPEN_IGNORE_DISABLED`. The copy at 0 is not consulted if the end footer is valid and poisoned.
- A primary and a copy that differ are not compared; the end footer wins. `hidden` for tapdisk 0.1/1.1 is read from the copy. `blktap:vhd/lib/libvhd.c:607 vhd_hidden`.
- A type other than 3 or 4 (including 0, 1, 5) is treated as fixed: more than the definition accepts (candidate).
- Creator `tap` version exactly 0.1 is rejected after the header is read.
- A dynamic header read is retried with 1 s sleeps. Checks: cookie, hdr_ver 0x00010000, data_offset all ones, block_size a power of two and at most 2 MiB, locator codes in {0, Wi2r, Wi2k, W2ru, W2ku, Mac, MacX}, checksum. `blktap:vhd/lib/libvhd.c:462 vhd_validate_header`.
- Guards candidates: block_size below 512 gives sectors per block 0 (division by zero); max_bat_size and table_offset are not bounded by the file. `blktap:vhd/lib/libvhd.c:2646 vhd_open_fast`, `blktap:vhd/lib/libvhd.c:1204 vhd_read_bat`.
- BAT read: `ceil(curr_size / 2 MiB)` entries, using the fixed 2 MiB shift, not the header's block_size; max_bat_size below that is refused. With a smaller block size the in-memory BAT is too short and reads index past it (unchecked; candidate guard). The same fixed shift sizes the batmap.
- Caching: with `VHD_OPEN_CACHED` the whole parent chain is opened at open time. `blktap:vhd/lib/libvhd.c:3888 vhd_cache_load`.

## reader: libvhd data read

`blktap:vhd/lib/libvhd.c:3668 vhd_io_read`, `blktap:vhd/lib/libvhd.c:3584 __vhd_io_dynamic_read`, `blktap:vhd/lib/libvhd.c:3476 __vhd_io_dynamic_read_link`.
- A read ending beyond curr_size: ERANGE. Fixed: offset = sector * 512, no check against the file length.
- Dynamic and differencing: unused BAT entry, or a clear bitmap bit, gives zero (dynamic) or goes to the parent (differencing). A dynamic disk with clear bits over non-zero data reads zeros (the definition gives bitmaps in dynamic disks no such role: candidate).
- Sectors beyond a parent's curr_size read as zero. Chain walk has no depth limit and no loop detection (candidate guard).
- Parent uuid and timestamp are NOT verified by libvhd reads.
- Raw parent (prt_uuid zero): read directly from the file; a short read is an error.
- A block that reaches past the end footer is cut: the rest is zero filled. The size arithmetic ignores the starting sector. `blktap:vhd/lib/libvhd.c:2024 vhd_read_at`.
- The batmap is ignored for reads.

## reader: parent locator resolution

`blktap:vhd/lib/libvhd.c:1779 vhd_parent_locator_get_impl`, `blktap:vhd/lib/libvhd.c:1691 vhd_parent_locator_read`.
- Slots 0..7 in file order; only `MacX`, `W2ku`, `W2ru` are used; `Wi2r`, `Wi2k`, `Mac` are skipped. The first that decodes and resolves wins; prt_name is not used.
- data_space below 512 is taken as sectors, a multiple of 512 as bytes, anything else is size 0 (slot fails). `blktap:include/libvhd.h:236 vhd_parent_locator_size`.
- data_len is not checked against data_space: it is used as the conversion input length (over-read; candidate guard).
- `MacX` must start `file://`; conversion to ASCII, so non-ASCII fails the slot. `blktap:vhd/lib/libvhd.c:1611 vhd_macx_decode_location`.
- `W2ku`/`W2ru`: UTF-16LE to ASCII, `\` to `/`, a leading `C:`/`c:` removed; other drive letters stay. `blktap:vhd/lib/libvhd.c:1641 vhd_w2u_decode_location`.
- A path starting `/` is used if readable, else (and for every other) it is joined to the child's directory. `blktap:vhd/lib/libvhd.c:1424 vhd_find_parent`.

## reader: tapdisk

- Open: libvhd open (retry once with logging); a `tap` creator version above 1.3 is refused. `blktap:drivers/block-vhd.c:782 __vhd_open`, `blktap:drivers/block-vhd.c:629 vhd_check_version`.
- A batmap that fails to read or validate (10 tries) stops a read-write open and is ignored on read-only. `blktap:drivers/block-vhd.c:465 vhd_initialize_bat`.
- Parent: only the uuid is compared (timestamp check commented out); sizes not compared. `blktap:drivers/block-vhd.c:982 vhd_validate_parent`.

## checker: vhd-util check, options and exit code

`-n file [-i] [-I] [-t] [-p] [-b] [-B] [-s] [-h]`. `blktap:vhd/lib/vhd-util-check.c:1196 vhd_util_check`.
- `-i` accept an invalid primary footer and use the copy (also accept primary/copy mismatch, and the last block overlapping the footer by one sector); `-I` skip parent uuid; `-t` skip the future-time checks; `-p` check the chain; `-b` data against bitmaps; `-B` skip BAT overlap tests (refused with `-b` or `-s`); `-s` statistics (no "is valid" line).
- Order: footer, then (types 3 and 4 only) header, open, differencing header, BAT, batmap, parent locators. The FIRST failure stops the file, prints a message and dumps the metadata; a failed file stops `-p`. `blktap:vhd/lib/vhd-util-check.c:1074 vhd_util_check_vhd`.
- A valid fixed disk prints NOTHING and exits 0.
- Exit code = positive errno of the failing step: usage 22 (`-h` 0), invalid structure 22 (EINVAL), missing file 2, read error 5, others as returned. `blktap:vhd/vhd-util.c:113 main`. Messages of the open itself depend on the libvhd log level.
- The zero-field tests use a helper that returns the INDEX of the first non-zero byte, so a non-zero byte only at index 0 passes. `blktap:vhd/lib/vhd-util-check.c:228 vhd_util_check_zeros`.

## check: footer location

Reads at `length - 512`, or `length - 511` when the length is not a multiple of 512 (short read of 511 expected; other remainders fail with an I/O error). Invalid primary: fails, or with `-i` falls to the copy. `blktap:vhd/lib/vhd-util-check.c:516 vhd_util_check_footer`.

## check: footer cookie

`conectix` only (`v_poison` fails here, unlike libvhd). `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer checksum

With the hidden exception for tapdisk 0.1/1.1. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer features

Bit 1 (reserved, 0x2) must be set; no bits other than 0x1 and 0x2. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer format version

ff_version must be 0x00010000. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer data offset

For every type other than 3 and 4, data_offset must be all ones. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer creation time

Timestamp more than 1800 s in the future fails; `-t` skips. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer creator version

Creator `tap` with version above 1.3 fails. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer geometry

Fails if the encoded geometry word is greater than the one computed from curr_size; smaller geometry passes. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer type

Must be 2, 3 or 4. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer saved and hidden

Each 0 or 1. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer reserved

The 426 bytes zero (index-0 gap above). `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer uuid

Not all zero; `repair` fixes this. `blktap:vhd/lib/vhd-util-check.c:242 vhd_util_check_validate_footer`.

## check: footer copy

Types 3 and 4 (and, with `-i`, after a bad primary): the copy at 0 passes all footer checks and equals the primary byte for byte (except hidden on tapdisk 0.1/1.1); with `-i` a difference takes the copy. A fixed primary ends the footer check at once. `blktap:vhd/lib/vhd-util-check.c:516 vhd_util_check_footer`.

## check: header cookie, checksum, version, data offset

Cookie, checksum, version 0x00010000, data_offset all ones; read at footer data_offset. `blktap:vhd/lib/vhd-util-check.c:320 vhd_util_check_validate_header`.

## check: header table offset

Non-zero, multiple of 512, and `table_offset + max_bat_size*4 <= length - 512`. `blktap:vhd/lib/vhd-util-check.c:320 vhd_util_check_validate_header`.

## check: header block size

Exactly one bit set; no upper bound here, but the following open refuses above 2 MiB (and locator codes it does not know). `blktap:vhd/lib/vhd-util-check.c:320 vhd_util_check_validate_header`, `blktap:vhd/lib/libvhd.c:462 vhd_validate_header`.

## check: header reserved

res1 zero and res2 zero. `blktap:vhd/lib/vhd-util-check.c:320 vhd_util_check_validate_header`.

## check: open

libvhd open with disabled disks allowed: end/short/copy footer search, header rules, tap 0.1 refused; an unopenable image stops here. `blktap:vhd/lib/libvhd.c:2695 vhd_open`.

## check: parent time

Differencing: prt_ts not more than 1800 s in the future (`-t` skips). The parent file's mtime is not compared. `blktap:vhd/lib/vhd-util-check.c:368 vhd_util_check_validate_differencing_header`.

## check: parent name

Differencing: prt_name decodes (UTF-16BE; LE for tap 0.1) to ASCII. `blktap:vhd/lib/libvhd.c:1676 vhd_header_decode_parent`.

## check: dynamic disk parent fields

Dynamic: prt_name, locators, prt_uuid, prt_ts all zero. `blktap:vhd/lib/vhd-util-check.c:368 vhd_util_check_validate_differencing_header`.

## check: BAT readable and size

File length `% 512` must be 0 or 511; BAT read needs max_bat_size >= ceil(curr/2 MiB); and `curr >> 21 <= max_bat_size`. `blktap:vhd/lib/vhd-util-check.c:755 vhd_util_check_bat`.

## check: BAT block clobbers headers

A used entry below the end of headers (header, BAT, batmap header and map, locators) fails. `blktap:vhd/lib/vhd-util-check.c:755 vhd_util_check_bat`, `blktap:vhd/lib/libvhd.c:744 vhd_end_of_headers`.

## check: BAT block clobbers footer

`entry + bitmap + block > length - 512` fails (tolerance of one sector with `-i` and a bad primary). Only the first `curr >> 21` entries are examined: a partial last block and entries beyond are unchecked. `blktap:vhd/lib/vhd-util-check.c:755 vhd_util_check_bat`.

## check: BAT overlap

Two used entries whose block ranges overlap fail (`-B` skips; quadratic). `blktap:vhd/lib/vhd-util-check.c:755 vhd_util_check_bat`.

## check: bitmap and data

Only with `-b` (or `-s`): the bitmap (and data) of each used block reads; with `-b` a non-zero sector with a clear bit fails (a sector with a non-zero byte only at offset 0 passes). `blktap:vhd/lib/vhd-util-check.c:703 vhd_util_check_bitmap`.

## check: batmap

Only when the disk has a batmap. It is read first, which already validates cookie, version <= 1.2 and checksum ("error reading batmap"); then size non-zero, covers max_bat_size bits, offset non-zero and 512-aligned, map ends before the footer. `blktap:vhd/lib/vhd-util-check.c:407 vhd_util_check_validate_batmap`, `blktap:vhd/lib/libvhd.c:1344 vhd_read_batmap`. A 1.1 disk without a valid batmap header is silently treated as having none.

## check: batmap full blocks

A set bit for a block with an unused BAT entry fails. A set bit is not compared with the block's bitmap. `blktap:vhd/lib/vhd-util-check.c:878 vhd_util_check_batmap`.

## check: locator entry

Each of 8: known code; code 0 means the whole 24-byte entry is zero (index-0 gap); else data_offset, data_space, data_len non-zero, locator ends before the footer, reserved zero. `blktap:vhd/lib/vhd-util-check.c:448 vhd_util_check_validate_parent_locator`.

## check: duplicate locator code

No code twice (all of Mac, MacX, W2ku, W2ru, Wi2r, Wi2k). `blktap:vhd/lib/vhd-util-check.c:915 vhd_util_check_parent_locators`.

## check: locator name and target

Every `MacX`/`W2ku`/`W2ru` slot must decode, its basename equal prt_name, and resolve to a readable file (a failure in any such slot fails, unlike the reader); at least one such slot must exist ("could not find parent"). `blktap:vhd/lib/vhd-util-check.c:915 vhd_util_check_parent_locators`.

## check: parent uuid

The found parent opens and its footer uuid equals prt_uuid; skipped with `-I` or a raw parent. `blktap:vhd/lib/vhd-util-check.c:487 vhd_util_check_validate_parent`.

## check: parent chain (-p)

Follows the chain by the reader's resolution, checking each parent; stops at a non-differencing disk or raw parent. No loop detection. `blktap:vhd/lib/vhd-util-check.c:1151 vhd_util_check_parents`.
