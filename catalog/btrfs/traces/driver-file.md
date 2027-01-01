# Trace: btrfs driver as writer of file data (linux v7.3)

Pointers: `linux:fs/btrfs/` at v7.3. Read from source, nothing run. Defaults: 4 KiB sectors, 16 KiB nodes. Older eras: unobserved.
Not owned: readers (`reader-kernel-file.md`), names (`driver-dir.md`), mkfs `--rootdir`, btrfs-convert, other writers.

## check: inline extent [BTRFS-FILE BTRFS-COMP]

- Where: writeback only, when the dirty range is `start == 0`, `end < sectorsize`, `end + 1 >= disk_i_size` (`inode.c:2418 btrfs_run_delalloc_range` → `inode.c:2307 run_delalloc_inline`). Tried before nocow and compression, so nodatacow and preallocating files can be inline.
- `can_cow_file_range_inline` (`inode.c:543`), size = i_size, data_len = compressed size, else size. All must hold: key offset 0; size <= sectorsize (and <= page); data_len < sectorsize; data_len <= node item limit; data_len <= `max_inline`; size >= i_size; not encrypted.
- Limits: `max_inline` default 2048 (`fs.h:352`), mount `max_inline=` parsed with no clamp (`super.c:442`), 0 = none. Node item limit = nodesize - 101 - 25 - 21 (`file-item.h:26`, `ctree.h:489`): 16237 at 16 KiB, 3949 at 4 KiB nodes.
- Result at 4 KiB/16 KiB: uncompressed ram_bytes <= 2048 by default, <= 4095 with max_inline >= 4095; never 4096. With `-n 4096`: <= 3949. Compressed inline: ram_bytes <= 4096 (4096 itself allowed), compressed bytes <= min(max_inline, 4095). With 64 KiB sectors (node 64 KiB) the sector rule allows up to 65535, so `max_inline` and the node item limit decide (not observed).
- Item (`inode.c:434 insert_inline_extent`): type 0, ram_bytes = i_size, encryption/other_encoding 0, data at byte 21. No free metadata space: falls back to a regular extent (`inode.c:605`, ret 1).

## check: inline extent after the file grows or changes [BTRFS-FILE]

- A write ending past the first sector, or a later writeback with i_size >= sectorsize, replaces the inline item with a regular extent (conditions above fail; `inode.c:5319 btrfs_cont_expand` → `inode.c:5079 btrfs_truncate_block` zeroes and dirties the unaligned old last block, from write `file.c:1066`, truncate up `inode.c:5407`, fallocate `file.c:3126`).
- Truncate up within the sector: rewritten inline with ram_bytes = new size (zero padded) if still within limits.
- So a finished v7.3 operation does not leave ram_bytes < i_size. Window (hypothesis): truncate-up updates the inode item at once, data writeback comes later; a commit between them, then a crash, leaves the short inline extent with the larger size, no item after it (NO_HOLES) or a hole item (without).
- Truncate down of an uncompressed inline extent: item shortened in place, ram_bytes = new size (`inode-item.c:590`). Of a compressed inline extent: item kept, the block is rewritten through page cache (`BTRFS_NEED_TRUNCATE_BLOCK`, `inode-item.c:600`, `inode.c:7993`).

## operation: compression, which files and which method [BTRFS-COMP]

- Never: NODATACOW or NODATASUM inode (`btrfs_inode.h:474`), also the property is refused there (`props.c:295`). Direct writes are never compressed (`direct-io.c:204`).
- Decision order (`inode.c:729 inode_need_compress`): defrag request (compress or "don't") > mount `compress-force` > inode NOCOMPRESS flag (no) > mount `compress`, inode COMPRESS flag or property, each gated by the sample heuristic (`compression.c`, `btrfs_compress_heuristic`). `compress-force` skips the heuristic and ignores NOCOMPRESS.
- A range of one sector or less that is not the inline candidate is never compressed (`inode.c:741`): no one-sector compressed regular extent.
- Method: defrag type > inode property > mount type (`inode.c:865`, `inode.c:2307`). `compress` / `compress-force` without value = zlib; `zlib[:1..9]` default 3, `zstd[:-15..15]`, `lzo` (level ignored); `no`/`none` off (`super.c:272`). Defrag default zlib (`defrag.c:1354`).
- Property `btrfs.compression` = zlib|lzo|zstd sets flag COMPRESS; `no`/`none` sets NOCOMPRESS; empty clears both (`props.c:314`). chattr +c writes the property with the current mount type, else zlib; chattr +m sets NOCOMPRESS (`ioctl.c:383-400`). New files inherit COMPRESS/NOCOMPRESS/NODATACOW from the directory (`inode.c:6606`).
- COMPRESS_LZO / COMPRESS_ZSTD incompat bits: set by a mount with that type (`disk-io.c:3234`); a remount sets the bit of the type in force before it, not of the new one (`super.c:1519` checks before the new options are copied), property (`props.c:340`), defrag (`defrag.c:1480`); zlib has none. Set even if no extent is written.

## check: compression fallback to plain [BTRFS-COMP]

- Regular (`inode.c:865 compress_file_range`): input taken in 128 KiB pieces (`compression.h:43`); kept only if compressed (rounded to a sector) + sectorsize <= input rounded: saves at least one sector. Else the rest of the range is written plain and the inode gets NOCOMPRESS, unless compress-force or a property (`inode.c:990`). So a file can mix compressed and plain extents, and keep flag NOCOMPRESS.
- Methods give up early (-E2BIG): output larger than input after 2 sectors, or output >= input (`zlib.c:240`, `zstd.c:470`, `lzo.c:260`).
- Allocation of a contiguous compressed extent fails: plain write (`inode.c:1029 submit_one_async_extent`).
- Inline: compressed only if smaller than i_size, else plain inline is tried (`inode.c:2307`).

## check: compressed extent sizes and framing as written [BTRFS-COMP BTRFS-FILE]

- Regular: ram_bytes = num_bytes = input rounded to a sector, <= 131072 (tail past i_size zero); disk_num_bytes = compressed length rounded up to a sector, pad zero (`inode.c:865`, `inode.c:1029`), at most 124 KiB at 4 KiB sectors (follows from the one-sector saving). offset 0.
- zlib: zlib stream with header (`zlib.c:163 zlib_deflateInit`). zstd: frame with windowLog <= 17 (`zstd.c:26-40`).
- LZO (`lzo.c:260 lzo_compress_bio`): LE32 total (counts itself), then per input sector LE32 length + one LZO1X stream; data may cross a sector boundary; if fewer than 4 bytes remain in the sector after a segment they are zeros and the next header starts at the next sector (`lzo.c:216-256`).
- Inline compressed: the compressor is given one whole sector (`len = blocksize`, `inode.c:2307`), but ram_bytes = i_size. So the stream or LZO segment decompresses to 4096 bytes, MORE than ram_bytes when i_size < 4096: normal driver output, not a damaged case (bears on BTRFS-VAL-COMPRESS-008, BTRFS-VAL-COMPRESS-008, BTRFS-VAL-COMPRESS-008). LZO inline = total, one segment length, one segment.

## operation: extent size limits and splitting [BTRFS-FILE]

- Delalloc range capped at 128 MiB (`fs.h:73`, `extent_io.c:399`): plain extents <= 128 MiB; the allocator may return less, then several items (`inode.c:1345 cow_file_range`). Compressed: 128 KiB input each.
- fallocate extents: up to 256 MiB per item (`inode.c:9227 __btrfs_prealloc_file_range`, `cur_bytes = min(num_bytes, SZ_256M)`), so preallocated (and then partly written) extents may exceed 128 MiB. Needs a data chunk with that much contiguous room (hypothesis: not on a 1 GiB volume).

## operation: overwrite that leaves an extent used in part [BTRFS-FILE BTRFS-COMP]

- COW writes a new extent; `btrfs_drop_extents` (`file.c:121`) splits the old item: front keeps offset, num_bytes cut; back gets a new key, offset += cut, num_bytes reduced; both keep disk_bytenr, disk_num_bytes, ram_bytes (compressed: offset is into the decompressed data). The whole extent stays allocated.
- Unaligned writes rewrite whole sectors.

## operation: holes, truncate, hole punching, NO_HOLES [BTRFS-FILE]

- Hole item (`file-item.c:184`): type 1, disk_bytenr 0, disk_num_bytes 0, offset 0, num_bytes = ram_bytes = length, compression 0.
- Expand (write past EOF, truncate up, fallocate starting past EOF): without NO_HOLES a hole item covers [old size rounded up, new rounded up) (`inode.c:5319`, `inode.c:5265 maybe_insert_hole`; preallocated ranges skipped); with NO_HOLES nothing.
- Punch (`file.c:2620`): partial edge blocks zeroed and rewritten (`btrfs_truncate_block`; a range inside one block leaves only that: no hole). Whole blocks: items dropped or split (`file.c:2363 btrfs_replace_file_extents`); without NO_HOLES `fill_holes` (`file.c:2038`) inserts or merges with neighbour hole items; with NO_HOLES a gap. Punching an existing hole changes nothing.
- Without NO_HOLES adjacent hole items are merged by punch, not necessarily by successive expansions (two adjacent hole items: hypothesis).
- Truncate down (`inode-item.c:441 btrfs_truncate_inode_items`): items at or past the new size deleted; the straddling one gets num_bytes = (size - key) rounded up to a sector, disk extent, offset, ram_bytes unchanged; tail of the last block zeroed by rewriting it. No hole item past EOF.

## operation: fallocate, KEEP_SIZE, writes into preallocation [BTRFS-FILE]

- Mode 0 / KEEP_SIZE (`file.c:3064 btrfs_fallocate`): type 2 items over holes and over everything past i_size that is not prealloc; ranges with data inside i_size untouched. Item: disk_bytenr != 0, offset 0. Inode flag PREALLOC set (`inode.c:9314`). KEEP_SIZE leaves i_size, so items lie past EOF; a truncate to the current size drops them (`inode.c:5407`, non-growing branch).
- Without NO_HOLES, a fallocate starting beyond EOF first inserts the hole from EOF to the start (`file.c:3126`), also with KEEP_SIZE (i_size stays, so items lie past EOF).
- Zero range (`file.c:2887`): prealloc replaces data and holes over whole blocks, partial edges zeroed in place; a range already preallocated is left alone.
- Write into prealloc: nocow path (`inode.c:2296 should_nocow`, `inode.c:1979`); on completion `btrfs_mark_extent_written` (`file.c:532`) splits into type 2 and type 1 items with the same disk_bytenr and own offsets, merging adjacent written ones. If the extent is shared or older than the last snapshot, COW instead (`inode.c:1826-1860`), plain even on a compress mount (`inode.c:1756 fallback_to_cow` → cow_file_range).

## operation: reflink and dedupe [BTRFS-FILE]

- Refused: source and destination differing in NODATASUM; offsets not sector aligned (length may end at source EOF) (`reflink.c:836 btrfs_remap_file_range_prep`).
- `btrfs_clone` (`reflink.c:396`): for regular and preallocated items the same disk_bytenr/disk_num_bytes with offset advanced and num_bytes trimmed to the range (compressed extents shared the same way; type 2 stays type 2). Holes: item or gap by NO_HOLES.
- Inline source (`reflink.c:165 clone_copy_inline_extent`): copied as an inline item only to destination offset 0 of a file not longer than it; otherwise the data is written as a new regular extent (no sharing).
- Destination past EOF: expanded first (`reflink.c:753`). Dedupe: same item changes, 16 MiB chunks (`reflink.c:20`, `reflink.c:711`); on disk indistinguishable from a clone.

## operation: swap file activation [BTRFS-FILE]

- Writes nothing to disk (`inode.c:10317 btrfs_swap_activate`). Requires: flags NODATACOW and NODATASUM, no COMPRESS; no holes, no inline, no compressed extent; extents not shared; chunks `single` profile on one device (`inode.c:10359-10560`). So a swap file on disk is an ordinary nodatacow file of regular or preallocated extents; flag BTRFS_INODE_COMPRESS and chattr +c are refused while active (`ioctl.c:389`).

## operation: verity enable [BTRFS-VERITY]

- Begin (`verity.c:583 btrfs_begin_enable_verity`): leftover verity items dropped, orphan item added (`verity.c:613`). Merkle tree written as VERITY_MERKLE items keyed by tree byte position, descriptor as VERITY_DESC offset 0 (descriptor item with size) and offset 1 onward; each item <= 2048 bytes (`verity.c:256`).
- Finish (`verity.c:528`): inode ro_flags RO_VERITY, orphan removed, compat_ro VERITY set, one transaction. A crash before it leaves items plus orphan item (BTRFS-VAL-VERITY-002). File extents are unchanged.
