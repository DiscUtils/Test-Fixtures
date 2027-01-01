# Trace: squashfs-tools-ng v1.3.2 (gensquashfs, tar2sqfs, libsquashfs)

Source root `squashfs-tools-ng:` = `squashfs-tools-ng/v1.3.2`. Line numbers are from the files as read; those marked `~` are approximate (+-3).
Common entry: `gensquashfs main` (`bin/gensquashfs/mkfs.c:146`) -> `process_command_line` (`bin/gensquashfs/options.c:198`) -> `sqfs_writer_init` (`lib/common/writer/init.c:45`) -> tree build (`fstree_from_dir` / `fstree_from_file`) -> `fstree_post_process` -> `pack_files` (`mkfs.c:~15`) -> `sqfs_writer_finish` (`lib/common/writer/finish.c:91`). tar2sqfs uses the same `sqfs_writer_init/finish` (`bin/tar2sqfs/tar2sqfs.c`), so every base/packing statement holds for both unless a section says otherwise. libsquashfs is the library under `lib/sqfs`.

## base: gensquashfs defaults
Image written by `gensquashfs -D <dir> out.sqfs` (or `-F list`) from a small tree, no other option. Output order is deterministic for any job count (`dequeue_block` reorders by `io_seq_num`, `lib/sqfs/block_processor/backend.c:262-335`).
Defaults: block_size 131072 (`SQFS_DEFAULT_BLOCK_SIZE`, `include/sqfs/super.h:39`), devblksize 4096 (`SQFS_DEVBLK_SIZE`, super.h:35), compressor `compressor_get_default()` (`sqfs_writer_cfg_init`, init.c:35-43; first that can be created of XZ, ZSTD, GZIP, LZ4, LZO, `lib/common/compress.c:14-40`; xz when built in), fs defaults uid/gid 0, mode 0755, mtime 0 (`options.c:93-96`; `fstree_init(&fs, cfg.fs_defaults)`, init.c:65), padding on, no export table, xattr writer created (init.c:161).
File order:
1. **Superblock** at 0, 96 bytes, never compressed. Written first with initial values (`sqfs_super_write` init.c:108; `lib/sqfs/write_super.c:14-39`), rewritten at the end (finish.c:159-161). Initial values (`sqfs_super_init`, `lib/sqfs/super.c:54-89`): magic, flags = NO_FRAGMENTS|NO_XATTRS|NO_DUPLICATES = 0x0010|0x0200|0x0040 (super.c:73-74), version 4.0, bytes_used 96, the six table-start fields 0xFFFFFFFFFFFFFFFF, block_log = log2(block_size) (super.c:85-86), modification_time = fs-defaults mtime (init.c:101-102 `fs.defaults.st_mtime`: 0 or `--defaults mtime=`; not the current time).
2. **Compression options block** at 96, only if the compressor's `write_options` returns > 0 (init.c:114-121 sets SQFS_FLAG_COMPRESSOR_OPTIONS 0x0400): u16 header `0x8000|size` (always "uncompressed") + payload (`sqfs_generic_write_options`, `lib/sqfs/comp/compressor.c:43-63`). Never compressed. See `## gensquashfs:--comp-extra`. Default gzip/xz/zstd: no block. lz4: always (8 bytes).
3. **Data blocks and fragment blocks** start at the file size then (96, or 96+2+payload), written when complete by `write_data_block` (`lib/sqfs/block_writer.c:155-198`) in `io_seq_num` order; a file's blocks are consecutive; fragment blocks when full or at `sqfs_block_processor_finish`. No alignment unless sort-file `align`. A block with no compression gain is stored raw with bit 24 set in its size (`backend.c:98-101`, `block_processor.c:34-43`).
4. **Inode table** at `inode_table_start` = file size after the last data block (`lib/common/writer/serialize_fstree.c:174`). Meta blocks (8192 payload bytes, 2-byte header, compressed unless no gain; `lib/sqfs/meta_writer.c:97-147`) written straight to the file (flags 0, init.c:171).
5. **Directory table** at `directory_table_start` = file size after the inode table's final flush (serialize_fstree.c:191). The directory meta writer is KEEP_IN_MEMORY (init.c:177-178); its blocks are written only here (`sqfs_meta_write_write_to_file`, meta_writer.c:194-212), so directory blocks always follow all inode blocks.
6. **Fragment table** only if at least one fragment block exists (else nothing written, `fragment_table_start`=0xFF..FF, NO_FRAGMENTS stays, `lib/sqfs/frag_table.c:129-135`): meta blocks of 16-byte entries {u64 start_offset, u32 size (bit 24 = raw), u32 0}, then a u64 location list, one entry per meta block (`lib/sqfs/write_table.c:20-81`); `fragment_table_start` points at the LOCATION LIST (write_table.c:64). With fragments: NO_FRAGMENTS cleared, ALWAYS_FRAGMENTS 0x0020 set, UNCOMPRESSED_FRAGMENTS 0x0008 set only if no fragment block is compressed (frag_table.c:143-155). `fragment_entry_count` = number of fragment blocks.
7. **Export table** only with `-e` (`## gensquashfs:--exportable`): same table form.
8. **ID table**, always (finish.c:139): u32 ids in first-use order, meta blocks + u64 location list, `id_table_start` -> list, `id_count` = distinct ids (`lib/sqfs/id_table.c:139-164`; ids appended at inode serialization, uid then gid per inode, serialize_fstree.c:150-158). One owner: 1 id, 1 meta block (6 bytes payload incl header, compressed unless no gain) + 8-byte list.
9. **Xattr table** (finish.c:146-157; `lib/sqfs/xattr/xattr_writer_flush.c:301-336`): none recorded -> nothing written, `xattr_id_table_start`=0xFF..FF, NO_XATTRS stays. Else kv meta blocks, id-entry meta blocks, then at `xattr_id_table_start` a header {u64 kv_start, u32 count, u32 pad} + u64 location list. Other detail `unobserved`.
Then `bytes_used` = file length at that point (finish.c:159); superblock rewritten; zero padding to a multiple of `devblksize` (4096) unless `--no-pad` (finish.c:62-89, 167-172). `bytes_used` is the length BEFORE padding.
Root inode ref = `(block<<16)|offset` of the root inode (last inode, `## check: inode order`; serialize_fstree.c:190).
Flags never set by the writers: UNCOMPRESSED_INODES/DATA/IDS/XATTRS (grep of `lib` and `bin`: only `bin/sqfsdiff/super.c:13-23` names them); NO_DUPLICATES is set unconditionally (super.c:74) although block dedup is active (`block_writer.c:56-120`).

## base: gensquashfs uncompressed metadata
No option in gensquashfs, tar2sqfs or libsquashfs stores a table uncompressed or sets the UNCOMPRESSED_* superblock flags (`options.c:15-43` long_opts; `bin/tar2sqfs/options.c:14-33`; no writer code sets the flags). What exists:
- Any meta block (inode, directory, fragment, export, id, xattr) is stored raw automatically when the compressor does not shrink it: header `offset|0x8000` when `do_block` returns 0 (`meta_writer.c:118-125`). Per block, with no superblock flag.
- Data/fragment blocks: raw when no gain (`block_processor.c:34-43`), or forced per file by sort-file keyword `dont_compress` (`bin/gensquashfs/sort_by_file.c:165-167` -> `SQFS_BLK_DONT_COMPRESS`, skipped at block_processor.c:31-32). The fragment block inherits DONT_COMPRESS from its fragments (`backend.c:205-207, 216-218`). A single fragment is never compressed alone (IS_FRAGMENT returns at block_processor.c:31); the combined fragment block is.
- Cannot be uncompressed by anything: superblock and compressor-options block (header bit 15 always set, never compressed).
- A base with all tables raw therefore needs a field edit (set bit 15 of each meta header, store raw bytes, set the flags): `unobserved`; `--comp-extra` never switches this.

## check: inode order
`fstree_post_process` (`lib/fstree/post_process.c:186-215`) numbers inodes with `alloc_inode_num_dfs` (post_process.c:16-57): for a directory, recurse into each subdirectory child first (name order), then number its direct children (name order, skipping resolved hard links); the root gets the last number (198-205). Child lists are kept `strcmp`-sorted on insert (`lib/fstree/mknode.c:14-31`). `sqfs_serialize_fstree` writes inodes in number order (serialize_fstree.c:176): the root inode is last, a directory's inode follows all its children. `reorder_hard_links` (post_process.c:147-184) moves a hard-link target before the first directory that lists it when the target would otherwise come later. Superblock `inode_count` = `fs.unique_inode_count` (finish.c:107). The directory table holds one listing per directory in the same order.

## check: directory header count
Path: `write_dir_entries` (serialize_fstree.c:60-109) -> `sqfs_dir_writer_begin/add_entry/end` (`lib/sqfs/dir_writer.c:165-329`). `sqfs_dir_writer_end` (dir_writer.c:284) calls `get_conseq_entry_count(offset, it)` (219-248); a new header starts when the next entry relative to the header's first entry `head`:
- has an inode ref in a different inode meta block: `(it->inode_ref>>16) != (head->inode_ref>>16)` (228); header start_block = that block (258).
- `inode_num - head->inode_num` > 32767 or < -32767 (231-234).
- would push the running size past 8192: size starts at `(offset + 12) % 8192` (offset = current position in the directory meta block, 12 = header size), each entry adds `8 + name_len`; break if `count > 0 && size > 8192` (225, 236-239). The first entry is always accepted. This is a position-in-metadata-block rule (mksquashfs instead compares bytes since the last index point, `squashfs-tools:squashfs-tools/mksquashfs.c:1401`).
- count reaches `SQFS_MAX_DIR_ENT` = 256 (`include/sqfs/dir.h:32`; 243-244): header count field 255 max.
Header (`add_header`, 250-282): {u32 count-1, u32 start_block, u32 inode_number of first entry}. Entry (304-323): {u16 offset = ref&0xFFFF, s16 inode_diff, u16 type (dir 1, file 2, symlink 3, bdev 4, cdev 5, fifo 6, socket 7; `get_type` 59-74; basic types always), u16 name_len-1} + name, no NUL. Hard-link entries use the target's inum/ref/mode (serialize_fstree.c:74-84). `inode_ref>>16` = byte offset of the inode meta block relative to `inode_table_start` (compressed size + 2 per earlier block, meta_writer.c:146).
Refusals: empty name or `inode_num<1` -> SQFS_ERROR_ARG_INVALID (dir_writer.c:191); unsupported mode -> SQFS_ERROR_UNSUPPORTED (187-189).

## DIR
- `dir_size` counts uncompressed header+entry bytes (dir_writer.c:280, 323); inode `size` = `dir_size + 3` (396, 401). Empty dir: no header, size 3.
- Inode `offset` = `dir_ref & 0xFFFF`, `start_block` = `dir_ref >> 16` taken at `sqfs_dir_writer_begin` (175-176; directory table blocks counted from the directory table start).
- nlink: dir inode nlink is overwritten with `node->link_count` (serialize_fstree.c:99-103).
- parent_inode: parent's inode number, 0 for root (serialize_fstree.c:91) (mksquashfs differs; reader effect `unobserved`).
- Entries in byte (`strcmp`) order (mknode.c:18).

## DIRIDX
`sqfs_dir_writer_create_inode` (dir_writer.c:357-428):
- EXT_DIR (type 8) if ANY: xattr index != 0xFFFFFFFF (383), start_block > 0xFFFFFFFF (383), `dir_size > 0xFFFF-3` = 65532 (384), or `ent_count >= DIR_INDEX_THRESHOLD` = 256 (24, 390-391). So 256 entries already extended (mksquashfs: from 257, `mksquashfs.c:4481`); 255 is basic. Else basic DIR (type 1).
- In `serialize_tree_node` no `make_basic` for directories (serialize_fstree.c:147 `!S_ISDIR`), so extended stays extended.
- Index: ONE index entry per directory HEADER, not per metadata block (`add_header`, dir_writer.c:265-281): {index = `dir_size` before the header (bytes into the listing), start_block = directory meta block position at the header (relative to directory_table_start), size = name_len-1, name = first entry's name}. Written by `write_dir_index` (`lib/sqfs/write_inode.c:48-81`): on disk u32 index, u32 start_block, u32 size, then the name (`sqfs_dir_index_t`, `include/sqfs/dir.h:115-130`). `inodex_count` = number of headers (u16, line 421); > 65535 headers `unobserved`. A directory with 2 headers (inode numbers > 32767 apart or refs in different inode meta blocks) gets 2 index entries within one directory meta block.
- Basic dir inode after the 16-byte inode header (write_inode.c:101-110): u32 start_block, u32 nlink, u16 size, u16 offset, u32 parent_inode. Ext dir (150-165): u32 nlink, u32 size, u32 start_block, u32 parent_inode, u16 inodex_count, u16 offset, u32 xattr_idx, then index entries.
- No option controls any of it; thresholds are compile-time.

## NAME
Names come from the directory scan (`bin/gensquashfs/fstree_from_dir.c:319-420`; `.` and `..` skipped at 319) or pack-file path components (`fstree_from_file.c`), stored by `fstree_mknode` (`lib/fstree/mknode.c:33-96`) with `strlen`; no length/'/'/charset validation read (`unobserved` for names > 255 bytes and special characters). Written raw in the entry (dir_writer.c:318-321), `size` field = len-1 (u16, 308). Empty name refused (191). Byte-order sorted (mknode.c:18). Duplicate names via pack-file paths: `unobserved`.

## gensquashfs:--block-size
`-b` -> `parse_size("Block size", ..., 0)` (`options.c:252-257`; K/M suffixes), failure exit 1. Validated only in `sqfs_super_init` (`super.c:59-66`): not a power of two, < 4096 or > 1048576 -> SQFS_ERROR_SUPER_BLOCK_SIZE ("initializing super block", init.c:101-105), exit non-zero; the output file is already opened (init.c:59) and an init failure does not unlink it: an empty file remains. Written: superblock `block_size` and `block_log` (super.c:71, 85-86). Also feeds `max_block_size` (init.c:138), xz/lzma default dictionary = block size (`compressor.c:183, 194`; min 8192) and the base of `dictsize=N%` (comp_opt.c:194). Default 131072. Last partial block of a file > block size becomes a fragment or (DONT_FRAGMENT) a short block.

## gensquashfs:--dev-block-size
`-B` (`options.c:264-274`): `parse_size`; < 1024 -> "Device block size must be at least 1024", exit 1; power of two NOT required (padding uses `%`). Effects: final image padding to this multiple unless `--no-pad` (finish.c:62-89, 167-172); sort-file `align` padding (block_writer.c:122-147; writes `size % devblksz` zeros, so it does not actually align). Superblock unchanged (`bytes_used` stays unpadded). Default 4096.

## gensquashfs:--no-pad
`cfg.no_pad` (options.c:218-220, long option only). `sqfs_writer_finish` skips `padd_sqfs` (finish.c:167). File length = `bytes_used`. With padding: zero bytes to the next multiple of devblksize; nothing if already aligned (finish.c:68-69).

## gensquashfs:--compressor
`-c name` (`options.c:232-251`): `sqfs_compressor_id_from_name` (`lib/sqfs/comp/compressor.c`; gzip, lzma, lzo, xz, lz4, zstd, names known whether or not built, 147-157). Unknown name -> "Unsupported compressor", exit 1 (244-248); a known but unbuilt one fails later at "creating compressor" (init.c:68-82), after the output was opened. Quirk: in the failure branch it tests `opt->cfg.comp_id == SQFS_COMP_LZO` (current id, not the new one) under WITH_LZO, and stores `comp_id = ret` (possibly negative): `-c lzo` behaviour in the tested build `unobserved` (LZO via `lzo_compressor_create`, init.c:70-77, `lib/common/comp_lzo.c`). Written: superblock `compression_id` (init.c:101-102; 1 gzip, 2 lzma, 3 lzo, 4 xz, 5 lz4, 6 zstd). One compressor object for data, fragment, inode, directory and all tables (init.c:171-178; `sqfs_write_table`). lzma (id 2): `lzma_alone_encoder`, no options block (`lzma.c:35-38`); the kernel has no lzma decoder in v7.3 (`unobserved` here).
No-gain rule per compressor: gzip returns 0 when not smaller (`gzip.c:~215`), xz when `written >= size` (`xz.c:124`), zstd `ret < size ? ret : 0` (`zstd.c:75`); lz4 returns the LZ4 size with no explicit no-gain check (`lz4.c:81-88`): there is no raw fallback, an expanded result is stored as compressed (callers store compressed whenever ret > 0: `block_processor.c:39-43`, `meta_writer.c:118`). lzma keeps an equal-size result compressed (`lzma.c:78`).
Defaults (`sqfs_compressor_config_init`, compressor.c:159-218): gzip level 9 window 15; lzo lzo1x_999 level 8; zstd level 15; xz level 6, dict = block size (min 8192), lc 3 lp 0 pb 2; lzma level 5; lz4 none.

## gensquashfs:--comp-extra
`-X list` (`options.c:298-300`), parsed in `sqfs_writer_init` by `compressor_cfg_init_options` (`lib/common/comp_opt.c:156-244`) before the output is opened (init.c:53-63). `-X help` prints help and exits 0 (options.c:347-351). Order with `-c` does not matter (parsed after options). Grammar: comma separated, `getsubopt` tokens `window level algorithm dictsize lc lp pb` (94-113) or a bare flag word. Per compressor (`opt_available`, 115-123): gzip {window, level}; xz and lzma {level, dictsize, lc, lp, pb}; zstd {level}; lzo {level, algorithm}; lz4 none. Unavailable token -> "Unknown compressor option", exit 1; missing value -> error; range (`value_range`, 125-154; constants `include/sqfs/compressor.h:329-385`): gzip level 1-9, window 8-15; xz level 0-9, dictsize 8192..1 MiB (`parse_size` with block size as % base), lc/lp/pb 0-4, `lc+lp<=4` else "Sum of XZ lc + lp must not exceed 4" (220-223); zstd 1-22; lzo level 0-9, algorithm lzo1x_1, lzo1x_1_11, lzo1x_1_12, lzo1x_1_15, lzo1x_999. Flag words: gzip `default filtered huffman rle fixed`; xz `x86 powerpc ia64 arm armthumb sparc extreme`; lzma `extreme`; lz4 `hc` (comp_opt.c:21-45, 65-78); unknown -> error. `sqfs_compressor_create` re-validates (gzip.c:259-271; xz.c:279-300; zstd.c:143-147; lz4.c:146-152).
Options block written at offset 96 (init.c:114-121), `0x8000|len` header then payload:
- gzip (`gzip.c:63-78`): only if level != 9, window != 15 or strategies != 0; 8 bytes {u32 level, u16 window, u16 strategies}; strategy bits default 0x1, filtered 0x2, huffman 0x4, rle 0x8, fixed 0x10 (`compressor.h:~285`). The word `default` sets bit 0x1, so the block IS written at 9/15. With several strategies each block is tried with all and the smallest kept (`gzip.c:127-166`).
- xz (`xz.c:45-60`): if flags != 0 or dict_size != block_size; 8 bytes {u32 dict_size, u32 filters}; the `extreme` bit is masked out of the stored flags (55) but the test uses unmasked flags, so `-X extreme` alone writes a block with filters 0 and dict = block size. Filter bits x86 0x1, powerpc 0x2, ia64 0x4, arm 0x8, armthumb 0x10, sparc 0x20 (`compressor.h:~300`). lc/lp/pb and level are not stored.
- zstd (`zstd.c:30-40`): only if level != 15; 4 bytes {u32 level}.
- lz4 (`lz4.c:37-47`): always; 8 bytes {u32 version = 1, u32 flags (1 = HC)}.
- lzo: omitted only for lzo1x_999 level 8 (`lib/common/comp_lzo.c:75-78`); else 8 bytes {u32 algorithm (lzo1x_1 0, _1_11 1, _1_12 2, _1_15 3, 999 4), u32 level}; a non-999 algorithm needs `level=0` or creation fails (241-246).
- lzma: never.

## gensquashfs:--num-jobs
`-j n` (`options.c:258-260`), `strtol`, < 1 -> 1 (341-342); default CPU count (init.c:18-33). `-Q n` backlog, default 10*jobs (344-345). Output order deterministic (backend.c:262-335); fragment-dedup timing under many jobs `unobserved`.

## gensquashfs:--defaults
`-d "uid=,gid=,mode=,mtime="` (`options.c:275-277`, 89-96) -> `fstree_init` (init.c:65; `lib/fstree/fstree.c:31-91`; values are `strtol` base 0, so `mode=755` is decimal): attributes of implicitly created directories and the root of a pack file; mtime also becomes superblock `modification_time` (init.c:101-102). Defaults 0/0/0755/0. With `-D` only, attributes come from the scanned tree except the root, which keeps the defaults; times are the default unless `-k` (`fstree_from_dir.c`: `unobserved` in detail).

## gensquashfs:--no-tail-packing
`-T` (`options.c:229-231`). `pack_files` (`mkfs.c:58-59`): `if (no_tail_packing && filesize > cfg.block_size) flags |= SQFS_BLK_DONT_FRAGMENT`; so files <= block size are still fragmented. tar2sqfs: `bin/tar2sqfs/process_tarball.c:29-30` (option `options.c:98,148`). Effect in `end_file`: see `## an unknown case`.

## FRAG
Path `lib/sqfs/block_processor`: `begin_file` (frontend.c:84-109; inode created as FILE with fragment 0xFFFFFFFF, line 99-100) -> `append` cuts at `max_block_size` (111-174) -> `end_file` (176-215).
- File size an exact multiple of block size: no tail, a sentinel LAST block is added (183-188); no fragment.
- Empty file: no blocks, no sentinel (184), blocks_start 0, size 0, fragment 0xFFFFFFFF.
- Trailing partial block of any size (even 1 byte) becomes a fragment unless DONT_FRAGMENT (190-200). A file smaller than a block is a single fragment (FIRST_BLOCK set, no sentinel, 193-194).
- `process_completed_fragment` (`backend.c:130-260`): dedup by xxh32+size and byte compare (`chunk_info_equals`, block_processor.c:99-150) unless DONT_DEDUPLICATE (151); a fragment that would overflow the block flushes the current fragment block first (178-190); new block takes the next table index (196); offset = bytes already in the fragment block; recorded into the inode (247-248, dedup hit 169-171). No padding inside the fragment block. Order of fragments = packing order (name-sorted tree order unless `--sort-file`; tar2sqfs packs in tar member order).
- Fragment block compression: the combined block is compressed, raw if no gain with bit 24 in the table entry size (backend.c:98-111).
- Sparse: an all-zero block is dropped unless IGNORE_SPARSE (`block_processor.c:19-23`): inode made extended, `sparse` += size, block size entry 0 (backend.c:88-96, 138-146). Such files are EXT_FILE (type 9). All-zero tail: sparse, nothing stored.
- Whole-file block dedup: `deduplicate_blocks` (`block_writer.c:56-120`) at LAST_BLOCK compares the file's block list to earlier files and truncates the file, sharing `blocks_start`; off with `dont_deduplicate` (69-73).
- File inode: basic (type 2: u32 blocks_start, u32 frag_index, u32 frag_offset, u32 file_size, then u32 sizes) unless xattr, nlink > 1, size > 4 GiB-1, blocks_start > 4 GiB-1 or sparse > 0, then EXT_FILE type 9 (`write_inode.c:111-123, 166-181`; `inode.c:172-235`; `serialize_fstree.c:127-148`: link_count > 1 forces extended and `make_basic` refuses nlink > 1, inode.c:~216). blocks_start of a fragment-only file: 0 (set only at LAST_BLOCK, backend.c:123-124).
- Fragment table: see base item 6. Block size field: low 24 bits size, bit 24 raw (backend.c:98-101).

## an unknown case
DONT_FRAGMENT comes from `--no-tail-packing` (files > block size only; tar2sqfs and gensquashfs) or from the sort-file keyword `dont_fragment` for any file (`sort_by_file.c:159-161`) via `fi->flags` -> `flags = fi->flags` (mkfs.c:55) -> `write_data_from_file` (`lib/common/data_writer.c:12-54`) -> `sqfs_block_processor_begin_file` (user flags masked by `SQFS_BLK_USER_SETTABLE_FLAGS` 0x3F, else UNSUPPORTED, frontend.c:91-92) -> `end_file`: with DONT_FRAGMENT the current block gets LAST_BLOCK instead of IS_FRAGMENT (190-192), written as a short data block of its real size; `fragment_index` stays 0xFFFFFFFF. If no other file yields a fragment the image has no fragment table (NO_FRAGMENTS stays).

## gensquashfs:--exportable
`-e` (`options.c:289-291`) -> dir writer created with `SQFS_DIR_WRITER_CREATE_EXPORT_TABLE` (init.c:184-188; dir_writer.c:150-158, array pre-filled 0xFF). Every `sqfs_dir_writer_add_entry` stores `inode_ref` at `export_tbl[inum-1]` (dir_writer.c:100-127); the root is added in `sqfs_dir_writer_write_export_table` (430-458) called after the fragment table and before the ID table (finish.c:122-134). `sqfs_write_table` of u64 refs; `export_table_start` -> location list; flag EXPORTABLE 0x0080 (455-456). tar2sqfs `--exportable` identical (`bin/tar2sqfs/options.c:26`).

## gensquashfs:--pack-file
`-F file` (`options.c:301-303`) -> `fstree_from_file` (mkfs.c:123). Keywords `dir slink link nod pipe sock file glob` (`fstree_from_file.c:356-363`), line `<kw> <path> <mode> <uid> <gid> [extra]` (help `options.c:136-161`). Missing parents are implicit directories with `--defaults` attributes. Without `-D` the pack dir is the pack file's directory (options.c:370-383). One of `-F`/`-D` required, else exit 1 (353-356). A `file` entry without input path reads the same path under the pack dir (mkfs.c:26-37). Syntax errors: message with line, exit 1 (messages in `## option check 2026-12`).

## gensquashfs:--pack-dir
`-D dir` (`options.c:304-311`). Alone: `fstree_from_dir` (mkfs.c:178-180) scans the directory; special files packed as such (`fstree_from_dir.c:322-420`). `-o`, `-k`, `-x` scan flags (`-x` is ignored with `-F`, mkfs.c:193-197).

## gensquashfs:--sort-file
`-S file` (`options.c:320-322`) -> `fstree_sort_files` (mkfs.c:200-203): packing order by priority (stable) and per-file flags `dont_fragment` 0x04, `align` 0x02, `dont_compress` 0x01, `dont_deduplicate` 0x08, `nosparse` 0x10, plus `glob`, `glob_no_path` (`sort_by_file.c:151-173`). Only way to store file blocks raw; `align` does not really align (block_writer.c:122-147). Does not change inode numbers.

## gensquashfs:--set-uid / --set-gid / --all-root
`options.c:212-228`; `strtol(optarg,NULL,0)`, no error check. `override_owner_dfs` (mkfs.c:132-144, 187-188) before `fstree_post_process`. Changes ID table content and inode uid_idx/gid_idx.

## gensquashfs:--keep-time / --keep-xattr / --one-file-system / --selinux / --xattr-file
Scan flags (`options.c:278-291, 312-319`; `-x` only with HAVE_SYS_XATTR_H, `-s` only WITH_SELINUX). Xattrs force extended inodes (serialize_fstree.c:145-148) and the xattr tables (base item 9). `-A`: `xattr_open_map_file` (mkfs.c:165). Detail: `## XATTR` and `## option check 2026-12`.

## gensquashfs:--force
`-f` -> outmode OVERWRITE (options.c:292-294); without it `sqfs_open_file` (init.c:59) refuses an existing file (`O_EXCL`, `lib/sqfs/unix/io_file.c:162-167`).

## gensquashfs:--quiet / --help / --version
Output only (options.c:295-297, 323-335).

## gensquashfs:env
`SOURCE_DATE_EPOCH` read by `lib/util/source_date_epoch.c:18` through `fstree_init` (`lib/fstree/fstree.c:114`): default mtime when `--defaults mtime=` absent; `--defaults mtime=` overrides it.

## tar2sqfs: differences
Same back end. Options: `--no-tail-packing` (same rule), `--no-skip`, `--no-xattr` (no xattr writer, init.c:161, finish.c:146), `--exportable`, `--root-becomes`, `--no-keep-time`, `--exclude-dir`, `--no-symlink-retarget`. Tar sparse regions are fed as sparse (`process_tarball.c:64-65`). Tree handling: `## tar2sqfs: member handling`.

## Parameter rules (summary)
- `-X` is checked against the compressor from `-c`, in any order.
- `-b` power of two 4096..1048576; `-B` >= 1024.
- `-T` does nothing for files <= block size.
- Nothing makes metadata, id or xattr tables uncompressed, disables the id table, or sets index thresholds; export table only with `-e`.
- Exactly one output file; one of `-F`/`-D` required.

## SB
Superblock facts not in `## base: gensquashfs defaults`, for all three tools (same back end).
- `inode_count` = `fs.unique_inode_count` (`squashfs-tools-ng:lib/common/writer/finish.c:107`): distinct tree nodes + root, NOT counting hard-link entries (`lib/fstree/post_process.c:186-215`; `map_inodes_dfs` skips `FSTREE_MODE_HARD_LINK_RESOLVED`, 134-145). A hard-link name adds no inode.
- `modification_time` = `fs.defaults.st_mtime` (`lib/common/writer/init.c:101-102`; `sqfs_super_init` `lib/sqfs/super.c:31`): the `--defaults mtime=` value, else `get_source_date_epoch()` (`lib/fstree/fstree.c:114`; `lib/util/source_date_epoch.c:14-45`: env `SOURCE_DATE_EPOCH` as a decimal u32, else 0; a non-number or value > u32 prints a WARNING and gives 0). It is not the newest inode mtime and not the build time.
- `root_inode_ref` = `fs.root->inode_ref` (`lib/common/writer/serialize_fstree.c:190`).
- `id_count` is a `sqfs_u16` (`include/sqfs/super.h:103`) while the id table may hold 0x10000 entries (`lib/sqfs/id_table.c:80`; the 65537th distinct id fails SQFS_ERROR_OVERFLOW). With exactly 65536 ids `super->id_count = tbl->ids.used` (id_table.c:151) truncates to 0: `unobserved`.
- Flags after a normal build: NO_FRAGMENTS cleared only if a fragment block was written; NO_XATTRS cleared only if the xattr flush wrote tables (`lib/sqfs/xattr/xattr_writer_flush.c:309-313, 335-336`); EXPORTABLE only with `-e`; NO_DUPLICATES always set (`super.c:73-74`). No other flag is ever set.

## ID
- `sqfs_id_table_id_to_index` (`lib/sqfs/id_table.c:69-85`): linear search of the ids so far; a new id is appended (index = count so far), up to 0x10000 entries, else SQFS_ERROR_OVERFLOW (reported "storing filesystem tree", serialize_fstree.c:200).
- Assigned in `serialize_tree_node` (serialize_fstree.c:150-158) per inode in inode-number order (`fs.inodes[0..unique-1]`, root last), **uid first, then gid**. So the table order is: uid of inode 1, gid of inode 1 (if new), uid of inode 2, ... the root's ids last. Equal uid and gid share one entry.
- On disk: u16 `uid_idx`, `gid_idx` in the 16-byte inode header (`lib/sqfs/write_inode.c:91-92`); u32 ids in the table (`id_table_write`, id_table.c:139-164: `htole32`, `sqfs_write_table`, `id_table_start` = location list, `id_count`). Always written (finish.c:139), even if only id 0 (one entry).
- Sources: dir scan: `st_uid/st_gid` (`lib/fstree/mknode.c:55-56`); pack file: the `<uid> <gid>` columns, decimal, parse error if not digits or > 0xFFFFFFFF (`bin/gensquashfs/fstree_from_file.c:377-394, 486-500`); implicit directories and the root: `--defaults uid=/gid=` (default 0; 0..INT32_MAX else refused, `fstree.c:47-62`); tar2sqfs: header uid/gid (octal, base-256 or pax `uid`/`gid`; `lib/tar/read_header.c:76-86`, `bin/tar2sqfs/process_tarball.c:162-163`; value above 2^32 is truncated silently).
- `--set-uid/--set-gid/--all-root`: see pilot; `override_owner_dfs` (`bin/gensquashfs/mkfs.c:132-144`) sets every node including the root, no range check (`strtol`; -1 gives 0xFFFFFFFF).

## check: id table lookup
Writer side only: ids are looked up by value; equal ids share an index; index = position in first-use order (`## ID`). `uid_idx < id_count` always holds for these writers. Reader side not traced here.

## EXPORT
Beyond `## gensquashfs:--exportable`: one u64 per inode number (`export_tbl[inum-1]`, `lib/sqfs/dir_writer.c:100-127`), value = inode ref `(meta block offset from inode_table_start << 16) | offset`. A hard-link entry adds the target's inum and ref, so links change nothing. Unwritten entries would stay 0xFF..FF (pre-fill), but every inode is added by its parent's directory and the root in `sqfs_dir_writer_write_export_table` (dir_writer.c:430-458): no hole. Flag EXPORTABLE (0x0080) only with `-e` (tar2sqfs `--exportable`, `bin/tar2sqfs/options.c:~226`). `export_table_start` = location list (`sqfs_write_table`).

## INODE
Type choice (all tools; `serialize_fstree.c:111-167`, `lib/sqfs/inode.c`):
- Directory: basic or extended decided by `sqfs_dir_writer_create_inode` (`## DIRIDX`); never converted back (serialize_fstree.c:147 `!S_ISDIR`). Xattr -> extended (dir_writer.c:383).
- Regular file: created basic (type 2) (`lib/sqfs/block_processor/frontend.c:99`). Extended (type 9) if: an all-zero block was dropped (`sparse` > 0, `backend.c:88-96, 138-146`), file_size > 0xFFFFFFFF (`sqfs_inode_set_file_size`, inode.c:239-258), blocks_start > 0xFFFFFFFF, nlink > 1 (`make_extended` at serialize_fstree.c:127-129), or an xattr index (`sqfs_inode_set_xattr_index`, inode.c:73-81). Then `sqfs_inode_make_basic` for every non-directory without xattr (147-148) refuses when blocks_start/file_size > 0xFFFFFFFF, sparse > 0 or nlink > 1 (inode.c:205-224). file_size exactly 0xFFFFFFFF stays basic.
- Symlink, block, char, fifo, socket: basic (types 3, 4, 5, 6, 7); extended (10, 11, 12, 13, 14) only when an xattr index is set (inode.c:116-170). Hard links (nlink > 1) do NOT make them extended; the basic bodies carry `nlink` (`write_inode.c:124-149`).
- Written: 16-byte header {u16 type, u16 mode & ~S_IFMT (`write_inode.c:90`; `SQFS_INODE_MODE_MASK` = 0170000, `include/sqfs/inode.h:122`), u16 uid_idx, u16 gid_idx, u32 mtime, u32 inode_number} then the body (write_inode.c:100-214). Extended bodies end with u32 `xattr_idx` (0xFFFFFFFF = none), ext. symlink after the target bytes (182-197).
- `inode_number` = tree numbering (`## check: inode order`, `## check: hard links`). Inodes go to the inode meta writer in number order; `inode_ref = (block<<16)|offset` taken before the write (serialize_fstree.c:160-161). Inodes may straddle 8 KiB meta blocks.
- nlink = node `link_count`: file/symlink/device/ipc: 1 + resolved hard links; directory: 2 + number of ALL entries (every child of any type does `parent->link_count++`, `mknode.c:89-98`), not the POSIX subdirectory count.

## check: hard links
- Sources: pack-file `link <path> <mode> <uid> <gid> <target>` (mode/uid/gid parsed and ignored; `fstree_from_file.c:112-127`; `fstree_add_hard_link`, `lib/fstree/hardlink.c:16-37`: mode `FSTREE_MODE_HARD_LINK`, target canonicalized, `..` -> EINVAL); tar2sqfs: member with typeflag hard link (`read_header.c:138-140`, `process_tarball.c:143-154`; nothing else of the member is used, no data). gensquashfs `-D` does not detect hard links: each name its own inode (`fstree_from_dir.c:322-430`, no st_ino test).
- Resolved in `fstree_post_process` (`post_process.c:59-102, 186-215`): target looked up by path from the root, no creation; unresolvable -> "Resolving hard link ..." exit non-zero; link to a directory -> EPERM (`hardlink.c:~62-65`); cycle or link_count 0xFFFFFFFF -> EMLINK. Success: entry becomes `FSTREE_MODE_HARD_LINK_RESOLVED`, `target->link_count++`. A link to a link follows the chain. Forward references work (resolution is after the whole tree is read).
- Works for any non-directory: file, symlink, device, fifo, socket.
- Numbering: resolved links get no number (post_process.c:38-39); `reorder_hard_links` (147-184) moves a target numbered after the directory holding its first link to that directory's position, shifting the others by +1. A hard-linked file can therefore have a lower inode number than its DFS position. Directory entries of a link carry the target's inum/ref/type (`write_dir_entries`, serialize_fstree.c:74-84).
- On disk: one inode with nlink = 1 + links, several entries with the same inode number and ref.

## TIME
- `mod_time` u32 (`include/fstree.h:100`, `include/sqfs/inode.h:164`) from `sb->st_mtime` (`mknode.c:58`); a 64-bit time_t is truncated (negative or > 2^32 wraps: `unobserved`).
- gensquashfs `-D`: `st_mtime` replaced by `fs->defaults.st_mtime` unless `--keep-time` (`fstree_from_dir.c:408-409`). Pack file: every line gets the default mtime (`fstree_from_file.c:510`), except glob with `-keeptime` (51). Root: default mtime unless `dir /` line (allowed, `add_by_path.c:21-24, 45-50`, mtime = default).
- `--defaults mtime=N`: `strtol(,,0)`; < 0 "value must be positive", > INT32_MAX "value too large", exit non-zero (`fstree.c:71-78`). Applies to all nodes not kept, the root, and the superblock time. Default: SOURCE_DATE_EPOCH or 0 (`## SB`).
- tar2sqfs: `keep_time` default true (`bin/tar2sqfs/options.c:97`); `-k`/`--no-keep-time` -> `hdr->mtime = defaults mtime` (`process_tarball.c:156-158`), root too (206-207). Member time: octal/base-256 (two's complement if bit 63, `read_header.c:102-111`) or pax `mtime` (fraction cut off, `lib/tar/pax_header.c:14-29`). Clamp < 0 -> 0, > 0xFFFFFFFF -> 0xFFFFFFFF (`process_tarball.c:236-240`).
- Implicit directories: default mtime (`lib/fstree/get_by_path.c:64`).

## OWNER
- Mode: dir scan keeps all 12 permission bits (setuid, setgid, sticky) written as `mode & 07777` (`write_inode.c:90`). Pack file: octal <= 07777 else "mode must be an octal number <= 07777" (`fstree_from_file.c:474`); `st_mode = mode | keyword type` (511). tar2sqfs: `field & 07777` (`read_header.c:113-116`), type from typeflag. Symlinks always 0777 (`mknode.c:74-76`; tar `read_header.c:142`).
- Glob lines: `*` in mode/uid/gid copies from the scanned source (`GLOB_*_FROM_SRC`, `fstree_from_file.c:136-145, 469-500`).
- Implicit directories: `--defaults` mode (0755), uid, gid, mtime (`get_by_path.c:58-69`). A later explicit entry for the same directory replaces mode/uid/gid/mtime (`add_by_path.c:38-50`); any other existing name -> EEXIST (tar2sqfs: `perror(name)`, exit 1; gensquashfs: "<file>: <line>: <path>: File exists").
- `--defaults mode=`: `S_IFDIR | (u16)value`, 0..07777 (`fstree.c:63-70`).

## SYMLINK
- Dir scan: `readlinkat` into st_size+1 buffer (`fstree_from_dir.c:359-382`). Pack file: `slink <path> <mode> <uid> <gid> <target>`, target = rest of line (may contain spaces; trailing blanks are kept, `fstree_from_file.c` trims only the left side); mode parsed but inode mode 0777; missing target -> "missing argument for slink" (505). tar2sqfs: ustar `linkname` (100 bytes), GNU `K` record (limit `TAR_MAX_SYMLINK_LEN`), pax `linkpath`.
- Inode basic type 3: {u32 nlink, u32 target_size = strlen} + target bytes without NUL (`write_inode.c:124-134`; `tree_node_to_inode` serialize_fstree.c:37-42); extended type 10 adds the u32 xattr index after the target (182-197). No length or content validation (>= 4096 bytes `unobserved`). Directory entry type 3.
- tar2sqfs `--root-becomes` retargets targets that start with the root prefix + '/' (`process_tarball.c:277-295`) unless `--no-symlink-retarget` (hard links always).

## DEV
- Pack file `nod <path> <mode> <uid> <gid> <c|b> <major> <minor>` (`add_device`, `fstree_from_file.c:72-99`): `sscanf("%c %u %u")` else "expected '<c|b> major minor'"; `c/C`, `b/B` else "unknown device type"; `st_rdev = makedev(maj, min)` (host/glibc).
- Dir scan: `st_rdev` (`mknode.c:78-81`). tar2sqfs: header `devmajor`/`devminor` (or pax) -> `makedev` (`read_header.c:88-100`), `sb.st_rdev` (`process_tarball.c:164`); fields are parsed for any type, used only for char/block.
- On disk: `tree_node.data.devno` is u64 (`include/fstree.h:116`), inode field u32 (`inode.h:187, 205`): `inode->data.dev.devno = node->data.devno` (serialize_fstree.c:46, 50) truncates silently to the low 32 bits. glibc `makedev` = `(min&0xff) | ((maj&0xfff)<<8) | ((min&~0xff)<<12) | ((maj&~0xfff)<<32)`; the stored 32 bits are the kernel's new encoding (minor 20 bits, major 12 bits); a major above 4095 loses its high bits with no warning or refusal. Equal to the old 16-bit form for major and minor < 256. Compared with mksquashfs bytes for large values: `unobserved`. Which encoding is used for minor/major above the 32-bit window by a non-glibc host: `unobserved`.
- Body type 4 (block) / 5 (char): {u32 nlink, u32 devno} (`write_inode.c:135-142`); ext. 11 / 12 add u32 xattr index (198-206). nlink = link_count. Mode word has permission bits only. Directory entry type 4 / 5 (`dir_writer.c get_type` 59-74).
- Dir scan needs real device nodes (privileged); use the pack file `nod`.

## IPC
- Pack file `pipe` / `sock` lines (`fstree_from_file.c:360-361`, no extra); dir scan any S_IFIFO / S_IFSOCK (`fstree_from_dir.c:327-351`) unless a glob `-type` filter drops it. tar2sqfs: fifo typeflag only; there is no tar socket type; an unknown typeflag -> "unknown entry type", member skipped (fatal with `--no-skip`; `process_tarball.c:314-317`, skip handling 342-360).
- Body: basic type 6 (fifo) / 7 (socket) {u32 nlink} (`write_inode.c:143-149`); extended 13 / 14 {u32 nlink, u32 xattr_idx} (207-214). Directory entry type 6 / 7.
- Oddity: `sqfs_inode_make_extended` writes `data.dev_ext.xattr_idx` for FIFO/SOCKET (`inode.c:152-155`), the setter then writes `ipc_ext.xattr_idx` (inode.c:105-107); the writer emits `ipc_ext` fields (write_inode.c:209-212). The setter runs after make_extended, so the written `ipc_ext.xattr_idx` is the intended index.

## FILE
- Path: dir scan stores the relative path (`fstree_from_dir.c:383-406`); pack file `file <path> <mode> <uid> <gid> [<source>]`, source defaults to the packed path relative to the pack dir (`add_file`, `fstree_from_file.c:101-110`); `pack_files` (`mkfs.c:15-70`: `chdir(packdir)`, open, `write_data_from_file`, `lib/common/data_writer.c:12-54`) -> block processor. Unopenable file: `perror(path)`, exit non-zero, the output file is deleted (`lib/common/writer/cleanup.c:28-39`). tar2sqfs streams member data (`process_tarball.c:19-92`).
- Layout: full blocks of block_size, then one tail piece (fragment unless DONT_FRAGMENT; none if size is a multiple), `## FRAG`. Block size word: low 24 bits stored size, bit 24 = stored raw (`backend.c:98-101`), 0 = sparse block.
- Basic body: u32 blocks_start, u32 fragment_index, u32 fragment_offset, u32 file_size, then u32 per block (`write_inode.c:111-123`); no fragment: index and offset 0xFFFFFFFF (`frontend.c:100`). Extended: u64 blocks_start, u64 file_size, u64 sparse, u32 nlink, u32 fragment_idx, u32 fragment_offset, u32 xattr_idx, then sizes (166-181).
- `blocks_start` is set only when a LAST_BLOCK is written (`backend.c:123-124`); a fragment-only or empty file keeps 0.
- File size is counted incrementally (`frontend.c:122-125`); > 4 GiB-1 -> type 9 (impractical for fixtures: `unobserved`). A file that changes while packing is not detected (size read once, data_writer.c:25).

## SPARSE
- Detection is by content: `block_processor.c:19-23` marks a block `SQFS_BLK_IS_SPARSE` if all bytes are zero and the file's flags lack `SQFS_BLK_IGNORE_SPARSE`. So an all-zero block in ANY file of gensquashfs or tar2sqfs (also a tar member with no sparse map) is dropped. Holes of the host file system are irrelevant.
- Full sparse block: nothing written, size entry 0, `sparse += size`, inode extended (`backend.c:88-96`). Tail piece all zero: no fragment, size entry set at its index to 0, `sparse += size`, fragment fields stay 0xFFFFFFFF (`backend.c:138-146`); the block-size array then holds one entry more than the full blocks. All-zero file: only 0 entries; its `blocks_start` is 0 (`lib/sqfs/block_writer.c:63-67`).
- Sort-file keyword `nosparse` (flag 0x10, `sort_by_file.c:151-173`) keeps zero blocks as data.
- tar2sqfs sparse members (old GNU `S`, pax 0.0/0.1 map, pax 1.0 map in data): gaps fed by `ostream_append_sparse` (`process_tarball.c:61-65`), which for the data-writer stream is the fallback that appends zero bytes (`lib/io/ostream.c:10-40`; `data_writer_ostream.c` sets no `append_sparse`), then dropped by the rule above. File size = realsize. Validation: entries ascending and `sum(count) == record_size` else "broken sparse file layout", member skipped (fatal with `--no-skip`) (`process_tarball.c:319-334`). A zero run inside a data region also becomes sparse.
- `sparse` field = bytes of dropped blocks (partial tail counted with its real size).

## DUP
- Whole-file block dedup is in the block writer (`lib/sqfs/block_writer.c:48-120`): at a file's last block the list of (xxh32, size) hashes of its blocks is searched for a consecutive run in all earlier blocks (any start, so it can match the middle of an earlier file); a byte compare follows (98) unless `HASH_COMPARE_ONLY`. On a match the new blocks are truncated off the output (119) and `blocks_start` points to the old ones. Zero hash (sparse placeholder) never matches (82). Off per file with sort-file `dont_deduplicate` (0x08; 69-73).
- Fragments: deduped in `process_completed_fragment` (hash + compare, `## FRAG`) unless DONT_DEDUPLICATE (`block_processor.c:151`); two identical small files share fragment index and offset.
- The superblock still carries NO_DUPLICATES (`## SB`). No option turns dedup off globally; tar2sqfs has no per-file control. Hard-linked files are one inode, not duplicates.

## XATTR
Sources:
- gensquashfs `-x/--keep-xattr` (only with HAVE_SYS_XATTR_H): `xattr_xcan_dfs` (`bin/gensquashfs/dirscan_xattr.c:124-205`) for each node, root first: `llistxattr`/`lgetxattr` (`xattr_from_path` 48-121; empty values skipped, 84), `sqfs_xattr_writer_add`; a key whose prefix is not `user.`, `trusted.`, `security.` makes `add` return SQFS_ERROR_UNSUPPORTED: gensquashfs fails (exit non-zero), it does not skip `system.*`. Then the map file and SELinux label; `sqfs_xattr_writer_end(xwr, &node->xattr_idx)`.
- `-A file` (`filemap_xattr.c:155-203`): `# file: <path>` starts a block (path canonicalized, matched with `strcmp`, leading `/` ignored, 225-240), `key=value` adds a pair, other `#` lines without `=` ignored (a `#` line with `=` is read as a pair), other lines "not a key-value pair". Values: `0x<hex>`, `0s<base64>`, else string, optionally double-quoted with `\\`, `\"`, `\NNN` octal escapes (20-95). Also works with `-F` (`mkfs.c:72-116`). `-s` SELinux (`selinux.c`): `unobserved`.
- tar2sqfs: pax `SCHILY.xattr.<key>` (raw value) and `LIBARCHIVE.xattr.<urlencoded key>` (base64) (`lib/tar/pax_header.c:143-168, 205-208`); `copy_xattr` (`process_tarball.c:94-134`) per member and for the root entry; other prefix -> "WARNING: squashfs does not support xattr prefix of <key>" and skipped, or "ERROR" exit with `--no-skip`; `-x/--no-xattr` ignores all (176-179, 209-212, no xattr writer). Hard-link members carry none (143-154).
- Model (`lib/sqfs/xattr/xattr_writer_record.c:49-145`): keys and values go into string tables with indices in FIRST-SEEN order (`lib/util/str_table.c:107-140`); a repeated key in one block replaces the value (88-95), an identical pair is ignored (85-86). `sqfs_xattr_writer_end` sorts the block's pairs numerically by `(key_idx<<32 | value_idx)` (`xattr_writer.h:33`), i.e. first-seen key order, NOT alphabetical; a block identical to an earlier one gets the earlier index (rbtree, 119-123); else index = `num_blocks`. No pairs -> 0xFFFFFFFF.
- Prefix ids: user 0, trusted 1, security 2 (`lib/sqfs/xattr/xattr.c:14-37`; key longer than the prefix); the key is stored without prefix (`write_key`, `xattr_writer_flush.c:35-66`).
- A node with an index is extended (`## INODE`); the index is the entry number in the xattr id table.

## check: xattr tables
`sqfs_xattr_writer_flush` (`xattr_writer_flush.c:301-346`), called last (`finish.c:146-157`):
- Nothing recorded: `xattr_id_table_start` = 0xFFFFFFFFFFFFFFFF, flag NO_XATTRS (309-313).
- Else, in order from `kv_start` = file size (319): key/value meta blocks (`write_kv_pairs` 193-225, flushed), blocks in order of first use: per pair {u16 type (prefix id, | 0x100 if out-of-line), u16 name_size} + key bytes, then {u32 value_size} + bytes, or for out-of-line {u32 8} + u64 reference (`write_key/write_value/write_value_ool`, 35-122).
- Out-of-line rule (`should_store_ool` 124-141): value used by >= 2 pairs overall (`str_table` ref count) AND longer than 8 bytes. The first occurrence stays inline and its position `(meta block offset from kv_start << 16) | offset` is remembered; every later pair with that value uses the flag and the reference (161-187). Values of <= 8 bytes are never out-of-line.
- id entries (`write_id_table` 227-256), meta blocks after `sqfs_meta_writer_reset`, starting at `id_start` = file size (326): {u64 ref of the block's first pair, u32 count, u32 size = bytes of the block's pairs}.
- Header at `xattr_id_table_start` = file size after the id entries (335): {u64 xattr_table_start = kv_start, u32 xattr_ids = num_blocks, u32 0} then u64 absolute offsets of the id-entry meta blocks (`locations[i] + id_start`, 338-339), count `ceil(num_blocks*16/8192)` (`alloc_location_table` 279-299) (`write_location_table` 258-277). The file ends with it (plus padding).
- Meta blocks use the writer's compressor, raw if no gain (315).
- A zero-length value from tar2sqfs or a map file is stored with size 0; the `-x` scan drops it (dirscan_xattr.c:84).

## gensquashfs: file list keywords
Keywords `dir slink link nod pipe sock file glob` (`bin/gensquashfs/fstree_from_file.c:355-364`). Line: keyword + whitespace, path (bare or double-quoted with `\"`, `\\`; `read_str` 396-432), octal mode, decimal uid, gid (`*` allowed for glob), optional extra. Empty lines and `#` lines skipped (554-562). Checks in order (434-542): unknown keyword -> "unknown entry type"; path with `..` -> "error in entry description"; empty path (root) only for `dir` and `glob` ("cannot use / as argument"); mode > 07777 or non-octal; uid/gid non-decimal or > u32; `slink`/`link`/`nod` without extra -> "missing argument". Any error: exit non-zero at that line. Unlisted parents are created implicitly (`## OWNER`); a path under a non-directory -> ENOTDIR (`get_by_path.c:41-44`). `file` with a missing source fails at pack time. Details of `nod`: `## DEV`; `link`: `## check: hard links`.

## tar2sqfs: member handling
Path: `bin/tar2sqfs/tar2sqfs.c:35-85` (stdin; raw or compressed tar auto-detected; unsupported compressor refused) -> `process_tarball` (`process_tarball.c:217-361`) -> `read_header` (`lib/tar/read_header.c:164-290`) -> `create_node_and_repack_data` (136-192) -> `fstree_post_process` -> `sqfs_writer_finish`.
- Header: magic `ustar\0`+"00", GNU `ustar  \0`, or all zero (V7) else "input is not a ustar tar archive!" (`read_header.c:20-38, 192-193`); bad checksum "invalid tar header checksum!", exit 1; two zero blocks end it (182-187).
- Names: ustar prefix+'/'+name only for POSIX magic (46-60), GNU `L` long name (`TAR_MAX_PATH_LEN`), pax `path`; `K` long link; pax global headers skipped (221-225). A NULL name or one failing `canonicalize_name` (`lib/util/canonicalize_name.c:32-60`, a `..` component) -> "skipping '<name>' (invalid name)", data skipped (`process_tarball.c:246-249`). Empty name or `./` -> root: mode, uid, gid, mtime (with keep_time), xattrs copied to the root; not a directory -> "'%s' is not a directory!" exit 1 (194-215, 296-298, 307-312).
- Types (`read_header.c:132-159`): '\0' and '0' file, GNU `S` sparse (file), '1' hard link, '2' symlink, '3' char, '4' block, '5' dir, '6' fifo; others "unknown entry type" -> skipped, or fatal with `--no-skip` (`process_tarball.c:314-317, 12-20`).
- Hard links: `fstree_add_hard_link` only (143-154); target resolved after the whole tar (`## check: hard links`).
- File data: `write_file` (19-92); premature end "unexpected end-of-file" exit 1; data of a non-regular member with size > 0 is not skipped and is read as the next header.
- Filters: `--exclude-dir` (`is_excluded`, data skipped), `--root-becomes` (prefix stripped, other members dropped, 255-305).
- Duplicate name -> EEXIST exit 1 (`add_by_path.c:38-42`).
- Cross references: `## OWNER`, `## TIME`, `## DEV`, `## IPC`, `## SYMLINK`, `## XATTR`, `## SPARSE`.
- Output file created in `sqfs_writer_init` before the tar is read; on a later error the output is unlinked (`lib/common/writer/cleanup.c:28-39`).

## option check 2026-12
Rules missing above (all from reading; none run). Pointers are under `squashfs-tools-ng:`.

- LZO quirk: an unknown `-c` name is let through only when the current `comp_id` is already LZO. `bin/gensquashfs/options.c:236`, `bin/tar2sqfs/options.c:171`
- Options G lacks: `-r`, `-E`, `-S` (symlink retarget meaning), `--no-skip`, `--no-xattr`, `--no-keep-time`. Options T lacks: `-D`, `-F`, `-A`, sort file, `--keep-time`, `--keep-xattr`, `--all-root`, `--set-uid/gid`, `--one-file-system`, SELinux. Note `-S` is `--sort-file` in G and `--no-symlink-retarget` in T. `bin/gensquashfs/options.c:14`, `bin/tar2sqfs/options.c:13`
- TRAP. Keeping xattrs and times is opposite in the tools: G scans xattrs only with `-x` and keeps mtimes only with `-k`; T copies both unless `-x` / `-k`. `bin/gensquashfs/fstree_from_dir.c:408`, `bin/tar2sqfs/options.c:199`
- `-F` without `-D`: input paths are relative to the pack file's directory; a pack file name with no `/` means the current directory. Sort, xattr and output files are opened before the `chdir`. `bin/gensquashfs/options.c:370`, `bin/gensquashfs/mkfs.c:21`
- `-k`, `-o` affect only the `-D` scan; glob lines have their own `-keeptime`, `-xdev`/`-mount`. `bin/gensquashfs/fstree_from_file.c:209`
- Lines are left-trimmed and empty ones skipped; `#` is a comment only as first non-blank character. TRAP: no right trim, so trailing blanks belong to the symlink target or source path (CR before LF is removed). `bin/gensquashfs/fstree_from_file.c:553`, `lib/io/get_line.c:67`
- A path may be double-quoted with only `\"` and `\\` escapes. The extra argument (source, target) is the raw rest of the line: quotes are not removed. `bin/gensquashfs/fstree_from_file.c:396`, `:502`
- TRAP. mode is read as octal; uid and gid as decimal. Errors: "unknown entry type", "error in entry description", "cannot use / as argument for %s.", "mode must be an octal number <= 07777", "uid & gid must be decimal numbers < 2^32", "missing argument for %s.". `bin/gensquashfs/fstree_from_file.c:377`, `:434`
- glob: creates the target directory, does not apply the line's mode/owner to it; `*` in mode/uid/gid copies from source (only glob). Options `-type` (b c d p f l s), `-name`, `-path`, `-xdev`, `-mount`, `-keeptime`, `-nonrecursive`, `--`; each must be followed by a blank, else "unknown option.". A name filter also drops (and does not recurse into) non-matching directories. `bin/gensquashfs/fstree_from_file.c:129`, `:209`
- An explicit entry for an implicitly created directory (and `dir /`) replaces its attributes once; a second one, or any other duplicate, is EEXIST "<file>: <line>: <path>: ...". `lib/fstree/add_by_path.c:38`
- No name-length limit anywhere: a component over 256 bytes is written (the field is len-1, u16). `lib/fstree/mknode.c:33`, `lib/sqfs/dir_writer.c:308`
- Line: `priority [flags] path`; priority is `-?digits` followed by blank ("Line must start with numeric sort priority."). Lines trimmed both sides, `#` comments. `bin/gensquashfs/sort_by_file.c:19`, `:276`
- Flags `[dont_fragment, align, dont_compress, dont_deduplicate, nosparse, glob, glob_no_path]`, comma separated, blank required after `]`; "Unknown flag `...`". `glob` uses FNM_PATHNAME, `glob_no_path` does not. `bin/gensquashfs/sort_by_file.c:130`
- TRAP. A file takes the first line that matches it; later lines are ignored for it. A line matching nothing only warns. Hard-link names and non-files never match. `bin/gensquashfs/sort_by_file.c:310`, `:357`
- Data is packed in ascending priority (default 0), ties in tree order. Inode numbers and directories do not change. `bin/gensquashfs/sort_by_file.c:212`
- A fragment block inherits `dont_compress` and `align` from any member; one fragment with `dont_compress` leaves the whole shared block raw. `lib/sqfs/block_processor/backend.c:205`
- `--defaults uid=,gid=,mode=,mtime=`: all `strtol` base 0; uid/gid/mtime 0..INT32_MAX, mode 0..07777. TRAP: `mode=755` is decimal (01363); write `0755`. Errors "Missing value for option %s", "%s: value must be positive", "%s: value too large", "Unknown option '%s'". `lib/fstree/fstree.c:31`
- Parsed before the output is opened. Errors "Unknown compressor option '%s'." (prints the value for a known token the compressor lacks), "Missing value for compressor option", "`%s` must be a number between %d and %d.", "Sum of XZ lc + lp must not exceed 4.", "Unknown lzo variant". `lib/common/comp_opt.c:156`
- TRAP. `level` is `strtol` with no junk check ("9x" is 9, "abc" is 0, which xz accepts). Repeated key: last wins; flag words accumulate. lzo and zstd take no flag words. `lib/common/comp_opt.c:156`
- `dictsize` must be 2^n or 2^n+2^(n-1) in 8192..1 MiB; `N%` is of the block size. A wrong shape (100000) fails at compressor creation, after the output file was opened. `lib/sqfs/comp/xz.c:35`, `lib/common/comp_opt.c:194`
- TRAP. lzma writes no block and compresses with dict = block size, ignoring `-X dictsize`; output of equal size is still stored compressed. `lib/sqfs/comp/lzma.c:35`, `:57`, `:78`
- A fragment block is flushed when the next fragment would push it past the block size (an exact fill stays). Its position in the data area is where the overflow happened; the last one is written at the end. `lib/sqfs/block_processor/backend.c:178`, `lib/sqfs/block_processor/block_processor.c:231`
- Block dedup matches a consecutive run of (size, raw bit, hash) starting anywhere earlier; the run may overlap the file's own blocks. Nothing is deduplicated within the first file; sparse blocks are not compared. `lib/sqfs/block_writer.c:56`
- No fragment block: no fragment table, start all ones, NO_FRAGMENTS. Otherwise ALWAYS_FRAGMENTS is set even with `-T`; UNCOMPRESSED_FRAGMENTS only if every fragment block is raw. NO_DUPLICATES is always set. `lib/sqfs/frag_table.c:123`, `lib/sqfs/super.c:15`
- TRAP. Another prefix (for example `system.posix_acl_access`) aborts G (`-x`: "storing xattr key-value pairs"; `-A`: exits with no message); T only warns and skips it (fatal with `--no-skip`). `bin/gensquashfs/dirscan_xattr.c:98`, `:166`, `bin/tar2sqfs/process_tarball.c:107`
- `-x` also gives the root the xattrs of the source directory (although not its mode or owner). `bin/gensquashfs/dirscan_xattr.c:139`, `:219`
- `-A` file: `# file: <path>` starts a block; `key=value`. TRAP: any other line containing `=` is a pair even if it starts with `#`; other `#` lines are ignored; else "not a key-value pair"; a pair before the first file: "no file specified yet". `bin/gensquashfs/filemap_xattr.c:180`
- `-A` values: `0x` hex, `0s` base64, else text, optional surrounding quotes, escapes `\\`, `\"`, `\ooo`; other backslashes stay. `bin/gensquashfs/filemap_xattr.c:19`
- `-A` paths are compared literally (no globs; `/` or `.` is the root); unmatched paths are silent; each match is printed to stdout even with `-q`. For a key repeated for one file, the first occurrence in the map file wins; a map value replaces a scanned one. `bin/gensquashfs/filemap_xattr.c:110`, `:225`
- T: `SCHILY.xattr.<key>` raw bytes, `LIBARCHIVE.xattr.<url-encoded key>` base64. A repeated key: the first record in the header wins. Root entry xattrs are copied; hard-link members carry none. `lib/tar/pax_header.c:143`, `bin/tar2sqfs/process_tarball.c:94`
- A value longer than 8 bytes with 2 or more references is stored once inline; later uses in other sets are out-of-line references. The count includes pairs of duplicate sets. `lib/sqfs/xattr/xattr_writer_flush.c:124`, `:153`
- TRAP. End of input at any point where a header is expected (truncated archive, short header) is success; one zero block alone is skipped, two end the archive. `lib/tar/read_header.c:175`
- GNU `L`/`K` records 1..65536 bytes, PAX header 1..65536 bytes ("rejecting PAX header with size %lu"): a large xattr fails the run. Global `g` headers are ignored. `lib/tar/read_header.c:199`, `include/tar/format.h:84`
- A PAX `x` header discards an `L`/`K` record that preceded it. `lib/tar/read_header.c:226`
- PAX keys used: uid, gid, path, size, linkpath, mtime, GNU.sparse.*, SCHILY/LIBARCHIVE xattr; all others ignored (also SCHILY.devmajor). mtime fraction is cut off. `lib/tar/pax_header.c:189`, `:14`
- Types '\0','0', `S` file; '1' hard link; '2' symlink; '3','4' devices; '5' dir; '6' fifo. Others (including '7') "unknown entry type", skipped (fatal with `-s`). No socket. A V7 entry of type '\0' with a trailing `/` becomes a regular file. `lib/tar/read_header.c:132`
- `-r DIR`: that entry becomes the root, members outside are dropped silently (a `./` entry too). Hard-link targets, and symlink targets unless `-S`, that start with `DIR/` become `/rest` (also a relative symlink target that happens to start so). `bin/tar2sqfs/process_tarball.c:255`
- `-E` is `fnmatch` without FNM_PATHNAME on the cleaned name: `*` crosses `/`. It does not by itself drop children of an excluded directory unless the pattern matches them; they recreate it as implicit. `bin/tar2sqfs/process_tarball.c:9`
- uid/gid above 32 bits are truncated silently. `bin/tar2sqfs/process_tarball.c:162`
