# Trace: Linux v7.3 as reader of file data

Pointers are in `linux` v7.3 `fs/btrfs/` unless a path says otherwise (`verity:` = `fs/verity/`, in the source cache but not in the `paths` of
sources.json). Read from source, nothing run. Nothing here is from before v7.3 (`older:` unobserved). "EIO" etc. is the errno of the read.
sector = 4096 unless said.

## check: tree-checker of EXTENT_DATA items [BTRFS-FILE BTRFS-COMP]

`tree-checker.c:207 check_extent_data_item`, run when the leaf is read. A failure rejects the **whole leaf** (-EUCLEAN; every item in it
becomes unreadable), not only the file. Checks in order:

| # | Line | Refused | Applies to |
|---|---|---|---|
| 1 | 217 | key offset not a multiple of sector | all |
| 2 | 232 | previous item in the leaf has another objectid (`check_prev_ino` 175; fs trees only; not for slot 0) | all |
| 3 | 241 | item size < 21 | all |
| 4 | 249 | type >= 3 | all |
| 5 | 262 | compression >= 4 | all |
| 6 | 269 | encryption != 0 | all |
| 7 | 277 | inline with key offset != 0 | inline |
| 8 | 287 | uncompressed inline: item size != 21 + ram_bytes. **Compressed inline returns here**: no check of ram_bytes or size | inline |
| 9 | 314 | data reloc tree only: compression, encryption or other_encoding != 0 | reg/prealloc |
| 10 | 326 | item size != 53 | reg/prealloc |
| 11 | 333 | ram_bytes, disk_bytenr, disk_num_bytes, offset or num_bytes not sector aligned | reg/prealloc |
| 12 | 344 | key offset + num_bytes overflows u64 | reg/prealloc |
| 13 | 356 | previous EXTENT_DATA of the same file **in the same leaf** ends after this key offset (inline end = ram_bytes rounded up, `:120 file_extent_end`); overlap across leaves is not seen | reg/prealloc only as current item |
| 14 | 376 | uncompressed, disk_bytenr != 0, ram_bytes != disk_num_bytes: only with CONFIG_BTRFS_DEBUG, a warning, **leaf still accepted** | reg/prealloc |

Not checked: num_bytes = 0; disk_num_bytes = 0; offset + num_bytes against ram_bytes or disk_num_bytes; other_encoding outside reloc;
ram_bytes of compressed or preallocated items; compressed size above 128 KiB; a non-zero compression on a preallocated item; the
relation to inode size; NO_HOLES. There is no tree-checker case for the verity item types.
Inode item (`:1281`): upper 32 bits of `flags` are ro_flags; an unknown ro flag is refused only on a read-write mount (`:1288`), unknown low flags always.

## operation: btrfs_get_extent, finding the item for an offset [BTRFS-FILE]

`inode.c btrfs_get_extent` (about 7232): searches (ino, EXTENT_DATA, start), else steps back one slot.
- The item found covers [key.offset, `file-item.c:1420 btrfs_file_extent_end`): **inline: always [0, sector)** whatever ram_bytes; else key.offset + num_bytes.
- start >= that end (or the slot is not this file's EXTENT_DATA): go to the next item (next leaf too). No further item of the file, or the next starts
  at/after start+len: hole. Next starts after start: hole [start, next). So a gap before, between or after items reads as zeros.
- **NO_HOLES is not consulted** on this path: an implicit hole reads the same on a volume with or without the feature.
- num_bytes = 0: the item covers nothing and is skipped like any passed item.
- A reg/prealloc item on a non-regular inode: -EUCLEAN. Inline items are accepted for any inode type (symlinks).
- Overlapping items across leaves: not detected here; the item at or before start is used until its end.

`file-item.c:1347 btrfs_extent_item_to_extent_map`:

| Item | Result |
|---|---|
| reg/prealloc, disk_bytenr 0 | hole (returns before compression is looked at: any compression value, offset, disk_num_bytes ignored) |
| reg, uncompressed | read num_bytes from logical disk_bytenr + offset + (pos - key.offset); ram_bytes replaced by disk_num_bytes (`:1389`) |
| prealloc, uncompressed | EXTENT_FLAG_PREALLOC: zeros, no IO, no checksum (`extent_io.c:1143`) |
| reg **or prealloc** with compression | compressed read; the PREALLOC flag is set only in the uncompressed branch, so a compressed "prealloc" item is **decompressed**, not zeros |
| inline | one sector at offset 0 |

## operation: inline extent read [BTRFS-FILE BTRFS-COMP]

`inode.c:7192 read_inline_extent`. Only the first folio. Data starts at item byte 21.
- Uncompressed: copy min(sector, ram_bytes), zero the rest of the sector. ram_bytes >= sector (tree-checker accepts it if the item size matches): only
  the first sector is returned; bytes from `sector` on come from following items or are a hole.
- Compressed: `inode.c:7151 uncompress_inline`: input length = item size - 21; wanted = min(ram_bytes, sector); zero from wanted to the sector end.
- ram_bytes < inode size: zeros after ram_bytes (rest of sector), then hole or following items. ram_bytes > inode size: read(2) stops at the size.
- A decompression error makes btrfs_get_extent return it: the read of the first sector fails.

## check: inode size against extents [BTRFS-FILE]

`extent_io.c:1053 btrfs_do_readpage`: a block at or past i_size is zeroed with **no extent lookup** (`:1090`); the tail of the block containing
i_size is zeroed after the IO (`:612` in `end_bbio_data_read`). So: size inside a block shows only the bytes up to size; preallocated or regular extents
and whole items past the size are never read (nor validated beyond the tree-checker); size beyond the last item reads as a hole.
The inode size alone ends the file.

## check: offset, num_bytes, ram_bytes, disk_num_bytes [BTRFS-FILE BTRFS-COMP]

- Uncompressed: ram_bytes is **ignored** (also smaller or larger than disk_num_bytes). offset + num_bytes beyond disk_num_bytes is not refused: the
  reader reads the logical addresses past the extent (`extent_io.c:1138`); result depends on what is there (and its checksums).
- Compressed: input is exactly disk_num_bytes at disk_bytenr (`compression.c:560`); the wanted output is [offset, offset + num_bytes) of the
  decompressed stream (`compression.c:565` cb->start = key.offset - offset; `:1193 btrfs_decompress_buf2page` skips what precedes). ram_bytes is
  **ignored** by the regular compressed read. offset past what the stream yields: zeros (stream succeeds).
- Shared extents and partly used extents need no extra state: each item is read by its own offset/num_bytes. Two file ranges of one compressed
  extent out of order are read by separate bios (`extent_io.c:1182`): each needs the stream decompressed from its start.

## check: regular compressed extent, common [BTRFS-COMP]

`compression.c:522 btrfs_submit_compressed_read`, `:1051 btrfs_decompress_bio`.
- Type by the item's compression (1 zlib, 2 LZO, 3 zstd); the super block's COMPRESS_LZO/COMPRESS_ZSTD flags are not consulted when reading
  (flags only set for a mount option, `disk-io.c:3233`; workspaces exist for all types).
- disk_num_bytes above 128 KiB (`compression.h:35`): the compressed bio cannot hold it, the read fails.
- On success the unfilled rest of the request is zeroed (`:1066 zero_fill_bio`): **a stream that yields less than the range reads zeros**. Surplus output is
  not copied and not an error.
- One stream per item; decompression stops as soon as the request is filled, so damage after that point is not seen.

## check: zlib stream [BTRFS-COMP]

Regular `zlib.c:338 zlib_decompress_bio`; inline `zlib.c:441 zlib_decompress`.
- A 2-byte zlib header (method 8, no preset dictionary, mod 31 = 0, input > 2) is skipped and the rest inflated raw with window bits (CMF>>4)+8:
  **the Adler-32 trailer is then not checked**. Otherwise zlib parsing with MAX_WBITS. Init failure: EIO.
- Regular: ends OK at stream end (sector padding after it ignored) or when the request is filled. Bad data or input ending before stream end: EIO.
- Inline: one call, Z_FINISH, output buffer one sector (larger with s390 hardware zlib, `zlib.c:90`). Fewer than wanted bytes: EIO (**unlike the regular
  path, which zero-fills**). More than wanted but stream end reached within the buffer: OK. A stream yielding more than the buffer: returns OK
  without copying anything when wanted bytes were produced (`ret != Z_STREAM_END` skips the copy) - contents undefined to this reader.

## check: LZO framing and errors [BTRFS-COMP]

Regular `lzo.c:413 lzo_decompress_bio`. LE32 total (counts itself), then repeated: LE32 segment length, LZO1X segment.
| Condition | Result |
|---|---|
| total > min(128 KiB, disk_num_bytes), or round_up(total, sector) < disk_num_bytes (`:448`) | EUCLEAN |
| segment length > lzo1x_worst_compress(sector) = 4419 (`:488`) | EIO |
| segment payload past disk_num_bytes (`:499`) | EUCLEAN |
| LZO1X error, including output above 4419 for one segment (`:510`; capacity is 4419, not the sector) | EIO |
| after a segment fewer than 4 bytes left in the sector (`:532`) | they are skipped; next length starts at the next sector |
- Segment payload may cross sectors; a length word never does (only ASSERT). Each segment's output is appended to the last; a segment may yield
  less or more than a sector without a check of its own.
- Loop ends when position >= total: fewer bytes than wanted read as zeros, including total 1..4 (no segments) in a one-sector extent.
- 64 KiB sectors: worst-case bound and padding boundaries follow the sector.

Inline `lzo.c:543 lzo_decompress`: item data length n = item size - 21: n <= 8 or n > 4419 + 8: EUCLEAN; first LE32 != n: EUCLEAN; second LE32 != n - 8:
EUCLEAN (**exactly one segment**); LZO1X error or output above one sector: EIO; output shorter than wanted: EIO (regular: zeros).

## check: zstd frame [BTRFS-COMP]

Regular `zstd.c:592 zstd_decompress_bio`, inline `zstd.c:685 zstd_decompress`.
- Stream decoder limited to window 128 KiB (`zstd.c:26`); a larger window or any decoder error: EIO.
- Regular: output taken a sector at a time; stops at request filled, end of **the first frame** (bytes after it ignored, further frames not decoded), or
  input exhausted. The last two return success: short output zero-filled, **also for a truncated frame the decoder consumes without an error**.
- Inline: one decoder call into a one-sector buffer. Output < wanted: EIO. Frame yielding more than a sector: success with the first sector.

## check: errors by compression, summary for field edits [BTRFS-COMP]

| Edit | Regular | Inline |
|---|---|---|
| stream shorter than the range / ram_bytes | zeros | EIO |
| stream longer (within a sector) | surplus ignored | surplus ignored |
| damaged stream | EIO (LZO header: EUCLEAN) | EIO (LZO lengths: EUCLEAN) |
| compression value changed to another valid one | that decoder's error or result | same |
Compressed data checksums cover the compressed bytes (CSUM's matter): an edit of them needs `recompute` to reach the decoder.

## operation: verity open and read [BTRFS-VERITY]

- A file is verity **only** by ro_flags BTRFS_INODE_RO_VERITY (`ioctl.c:209` sets S_VERITY). compat_ro VERITY is not consulted by the read path.
  Kernel without CONFIG_FS_VERITY: open gives EOPNOTSUPP. Open for write: EPERM. Direct IO falls back to buffered (`direct-io.c:1092`).
- Open (`file.c:3786`, `verity:open.c`) reads the descriptor; failure fails the **open**. Listing and stat still work.
- `verity.c:672 btrfs_get_verity_descriptor`: item (ino, VERITY_DESC 36, 0): le64 size, two le64 reserved, u8 encryption. Reserved != 0 (`:684`):
  EUCLEAN. size > INT_MAX: EUCLEAN. Encryption byte not checked; a missing or short header item reads as zeros (not an error there).
  Then items from (ino, 36, 1), contiguous by key offset (`:302 read_key_bytes`), **reading at most `size` bytes**: fewer stored than size: EIO (`:700`);
  more stored than size: silently truncated (no error from btrfs).
- `verity:open.c` then refuses: size > 16384 (EMSGSIZE); size < 256, version != 1, reserved bytes, salt_size > 32, data_size != inode size, sig_size past
  the end (EINVAL); unknown hash algorithm; log_blocksize < 10 or above page/block size.
- Merkle items (ino, VERITY_MERKLE 37, byte offset in tree): read a page at a time (`verity.c btrfs_read_merkle_tree_page`); missing bytes are **zero
  filled**, so a missing item shows as a hash mismatch, not as a lookup error.
- Verification: every block read below i_size, holes and inline data included (`extent_io.c:500 btrfs_verify_folio`, `:597`). A mismatch in data, tree or
  root hash (`verity:verify.c` "FILE CORRUPTED"): the folio is not set uptodate, read returns EIO; blocks that verify still read.
  A shortened smaller-but-valid `size`, or a changed descriptor, is caught only as far as the checks above and the root hash go.

## operation: interrupted verity enable (orphan item) [BTRFS-VERITY]

Without the RO_VERITY flag the verity items are never looked at: the file reads as an ordinary file of its inode size.
Orphan cleanup of an inode with nlink > 0 (`inode.c:3865`-3895) drops the VERITY_DESC and VERITY_MERKLE items and the orphan item, **whether or not
the flag is set**; it is a write (read-write mount), a read-only mount leaves them. `verity.c:462 rollback_verity` is the same drop in a live failure.
