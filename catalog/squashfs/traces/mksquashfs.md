# Trace: mksquashfs / sqfstar (squashfs-tools 4.7.5), pilot areas DIR, DIRIDX, NAME, COMP, META, FRAG

Source root: `squashfs-tools:squashfs-tools/` (tag 4.7.5). `M` = `mksquashfs.c`. Pointers are `file:line symbol`. Kernel v7.3 and squashfs-tools-ng v1.3.2 were not read in this unit (tng claims in the stubs are `unobserved` here).
The same binary is sqfstar (tar input; option parser M:6600-7130, flow M:7400-7500); mksquashfs is `main` (option parser M:7960-8300, flow M:8436-8969). Where sqfstar differs it is said.

Constants: `SQUASHFS_METADATA_SIZE` 8192 (squashfs_fs.h:37), `SQUASHFS_NAME_LEN` 256 (:50), `SQUASHFS_DIR_COUNT` 256 (:53), `SQUASHFS_START` 0 (:34), `SQUASHFS_IDS` 65536 (:47). Superblock struct squashfs_fs.h:294 = 96 bytes. `SQUASHFS_COMPRESSED_BIT` 1<<15 (metadata), `SQUASHFS_COMPRESSED_BIT_BLOCK` 1<<24 (data and fragment blocks) (:145,152).
Superblock flag bits (`SQUASHFS_MKFLAGS` squashfs_fs.h:113): NOI bit0, NOD bit1, NOF bit3, NO_FRAG bit4, ALWAYS_FRAG bit5, DUPLICATE bit6, EXPORTABLE bit7, NOX bit8, NO_XATTR bit9, COMP_OPT bit10, NOID bit11. Bit 2 is unused (a stub's "NO_FRAG bit 2" disagrees with the source: bit 4).

## mksquashfs:-comp
- Parse: scan of argv for `-comp` (M:7621): `lookup_compressor`; compressor not compiled in -> ERROR "not supported" + exit(1) (M:7625-7631). Two different `-comp` values -> exit(1) (M:7632-7638). sqfstar instead refuses any second `-comp` and any `-comp` after a `-X` (M:6654-6665). No `-comp` -> `lookup_compressor(COMP_DEFAULT)` = gzip (M:7651, Makefile:102,230).
- Default build (Makefile:225-239): GZIP, XZ, LZO, LZ4, ZSTD on; `LZMA_SUPPORT ?= 0`, `LZMA_XZ_SUPPORT ?= 0`: `-comp lzma` is refused in the default build, so the default build cannot produce id 2 (SQUASHFS-COMP-006 uses gensquashfs).
- Ids (squashfs_fs.h:287-292): gzip 1, lzma 2, lzo 3, xz 4, lz4 5, zstd 6. `write_filesystem_tables` sets `sBlk->compression = comp->id` (M:5949); superblock written by `write_superblock` (M:5959) at offset 0.
- Options block: `compressor_dump_options` (M:8725; sqfstar M:7407). Non-NULL: writes at offset 96 a u16 `size | 0x8000` (always raw, never compressed) then `size` bytes; position becomes 96+2+size; `comp_opts = TRUE` -> flag bit10 (M:8727-8760; sqfstar M:7430-7440). NULL: position 96, flag clear.
- Block compression: `mangle2` (M:628): compressed unless the `uncompressed` argument; `c_byte == 0 || c_byte >= size` -> raw copy returned as `size | 0x8000` (metadata) or `size | 1<<24` (data) (M:629-642). So a block that does not shrink is stored raw; stored size equal to block size is possible (SQUASHFS-COMP-020, SQUASHFS-COMP-021).
- `-X`: `compressor_options(comp, argv+i, argc-i)` (M:7963-7977): -1 -> "Unrecognised compressor option" exit(1); -2 -> exit(1). `compressor_options_post(comp, block_size)` runs after all options (M:8449); failure -> `EXIT_MKSQUASHFS`.
- Appending: comp, block size and flags come from the old superblock (M:8689-8708); `-comp`/`-X` ignored with the message at M:8802-8806.

### gzip (gzip_wrapper.c)
- `-Xcompression-level` 1..9 (:78-79), `-Xwindow-size` 8..15 (:94-95), `-Xstrategy a,b` among default, filtered, huffman_only, run_length_encoded, fixed (table :35-41; bit i of the strategy word = table index: default 1, filtered 2, huffman_only 4, rle 8, fixed 16; :192-193). Defaults level 9, window 15 (gzip_wrapper.h:43-44; the "8" in the :183 comment is stale).
- `gzip_options_post` (:152): exactly one strategy selected and it is `default` -> unselected. So `-Xstrategy default` alone writes no block; strategy value 1 only appears with another strategy (e.g. 3).
- `gzip_dump_options` (:174): NULL iff level==9 && window==15 && strategy_count==0 (:187-190). Else 8-byte struct {u32 compression_level, u16 window_size, u16 strategy}. Explicit all-default `-Xcompression-level 9 -Xwindow-size 15` writes no block.
- Several strategies: each selected strategy tried per data block, smallest kept (:395-421).

### xz (xz_wrapper.c; XZ_EXTENDED_OPTIONS off, Makefile:241)
- `-Xbcj` comma list: x86 bit0, powerpc 1, ia64 2, arm 3, armthumb 4, sparc 5, arm64 6, riscv 7 (table xz_wrapper.c:51-60, bit = table index). Unknown name -> exit; filter unsupported by liblzma -> exit. `filter_count` starts at 1, +1 per selected filter.
- `-Xdict-size N|N%`: percent must be 0<p<=100; absolute may have k/K/m/M, no fraction.
- `xz_options_post` (:189): absolute > block_size -> error; percent -> `block_size*pct/100`; < 8192 -> error; must be 2^n or 2^n+2^(n+1) else error. None given: `dictionary_size = block_size`. Max 1048576 (block size max).
- `xz_dump_options` (:251): NULL iff `dictionary_size == block_size && filter_count == 1`. Else 8-byte {u32 dictionary_size, u32 flags = OR of selected<<i}. Flag 0x100 (EXTREME) never written (tng only).

### lzo (lzo_wrapper.c)
- `-Xalgorithm` lzo1x_1, lzo1x_1_11, lzo1x_1_12, lzo1x_1_15, lzo1x_999 (stored 0..4, table :36); `-Xcompression-level` 1..9 (:97-98), valid only for lzo1x_999 (checked at post, :137-146). Default lzo1x_999, level 8 (lzo_wrapper.h:48).
- `lzo_dump_options` (:167): NULL iff algorithm lzo1x_999 && level 8. Else 8-byte {u32 algorithm, u32 level}; level stored only for lzo1x_999, else 0 (:182-183).

### lz4 (lz4_wrapper.c)
- `-Xhc` (:78). `lz4_dump_options` (:102) never NULL: 8-byte {u32 version = LZ4_LEGACY (1), u32 flags = hc ? 1 : 0}; COMP_OPT always set for lz4. Data are raw LZ4 blocks.

### zstd (zstd_wrapper.c)
- `-Xcompression-level` ZSTD_minCLevel..-1 or 1..ZSTD_maxCLevel (22) (:60-76; 0 refused; negative = fast levels); default 15 (zstd_wrapper.h:37). `zstd_dump_options` (:98): NULL iff level 15; else 4-byte {u32 compression_level}.

## mksquashfs:-b
- M:8116-8123: `parse_number(.., 1)` (k/M suffixes); `slog(block_size)==0` -> `mksquashfs_option_help` exit: power of two, 4096..1048576. Default `SQUASHFS_FILE_SIZE` 131072 (M:94). Written to `sBlk.block_size`, `block_log` (M:8908-8912). Appending: from old image (M:8697).

## mksquashfs:-noI
- `noI = TRUE` (M:8187-8189; alias `-noInodeCompression`); flag bit0.
- Passed as `uncompressed` to `mangle` for: inode table (`get_inode` M:669-671, `write_inodes` M:843), directory table (`write_dir` M:1505-1507, `write_directories` M:878), id table (`write_id_table` M:931 `noI || noId`), lookup/export table (M:5522-5523). It does NOT cover fragment table (noF), xattr (noX), data (noD), options block.
- Guard: `if(noI && noId) noId = FALSE` (M:8445): with -noI the NOID flag (bit11) stays 0 though the id table is uncompressed.
- Every metadata block then has header `0x8000 | len` (M:638-641); full block 0xA000.

## mksquashfs:-noId
- `noId = TRUE` (M:8191-8193; `-noIdTableCompression`): id table uncompressed (M:931), flag bit11, unless -noI also given (then reset, above).

## mksquashfs:-noD
- `noD = TRUE` (M:8195-8197); flag bit1. Per inode `inode->noD = noD` (M:3418). Deflator `mangle2(.., file_buffer->noD, 1)` (M:2727-2729): every data block raw, size word `len | 1<<24`. All-zero blocks are still holes (size word 0) unless `-no-sparse`.
- Fragment blocks use noF (M:2766), not noD.

## mksquashfs:-noF
- `noF = TRUE` (M:8199-8201); flag bit3. Fragment blocks `mangle2(.., noF, 1)` (M:2766) -> size word with bit24; fragment table metadata `generic_write_table(.., noF)` (`write_fragment_table` M:1887) -> headers bit15 set.

## mksquashfs:-noX
- `noX = TRUE` (M:8203-8205); flag bit8. `write_xattrs` (xattr.c:328): xattr data blocks `mangle(.., noX, 0)` (xattr.c:~350); xattr id table `generic_write_table(.., noX)` (xattr.c:377). No xattrs (`xattr_ids == 0`): returns `SQUASHFS_INVALID_BLK`, writes nothing (xattr.c:336-337); flag bit8 still set.

## mksquashfs:-no-compression
- M:8207-8208: noI = noD = noF = noX = TRUE; noId stays FALSE (id table uncompressed through noI). The options block is unaffected.

## mksquashfs:-no-fragments
- `no_fragments = TRUE` (M:8130-8131); per inode (M:3416). `is_fragment` FALSE (reader.c:162); `pre_duplicate` treats the file as `ceil(size/block_size)` blocks (M:2118-2120). Every file including small files and tails is blocks; last block short. Inode fragment = 0xFFFFFFFF, offset 0 (`empty_fragment` M:1778).
- Superblock `fragments = 0` (M:5934), flag bit4 (M:8914).
- `write_fragment_table` has no guard (M:1873-1887): `generic_write_table(0, ...)` writes no metadata block and no index, returns `get_and_inc_dpos(0)` = CURRENT end position (M:1853). So `fragment_table_start` = current position (the position the next table starts at), NOT -1 / 0xFFFF...FFFF. A stub of SQUASHFS-FRAG-001 expecting -1 for mksquashfs is wrong. -1 is written only for the lookup table with `-no-exports` (M:5937-5938) and the xattr table with no xattrs (xattr.c:336).
- Same for SQUASHFS-FRAG-002 (no tails, NO_FRAG clear): fragments 0, start = current position.

## mksquashfs:-always-use-fragments
- Aliases `-tailends`, `-always-use-fragments` (M:8133-8135) -> TRUE; `-no-tailends` -> FALSE (M:8137-8138). mksquashfs default FALSE (M:99); flag bit5 = final value (M:8914). sqfstar default TRUE (M:6700), `-no-tailends` turns off (M:6994-6995); sqfstar does not accept `-always-use-fragments`/`-tailends`.
- Decision `is_fragment` (reader.c:149): `!no_fragments && size != 0 && (size < block_size || (always_use_fragments && (size & (block_size-1))))`. Default: only files below block size are (whole) fragments; larger files' tails are short last blocks. With the option, non-multiple sizes get full blocks + tail fragment; exact multiples no tail (fragment 0xFFFFFFFF); empty files never (`empty_fragment`, M:1795).
- `get_and_fill_fragment` (M:1788): if current fill + tail > block_size the current fragment is queued (`write_fragment`) and a new one allocated (`allocate_fragment`, `fragments++`, M:1757); tail copied at offset = current fill. Tails packed contiguously, no alignment. Inode `fragment` = index, `offset` = byte offset in the uncompressed fragment block (M:1197-1199).
- Fragment block on disk: `frag_deflator` `mangle2(.., noF, 1)`; `orderer` sets `start_block = get_and_inc_dpos(size)`, `size = c_byte` (M:2791-2793). Fragment blocks land in the data area in completion order, interleaved with file data; the last partial fragment is flushed by the `get_frag_action` loop (M:8886) before the tables, so it sits directly before the inode table.
- `squashfs_fragment_entry` 16 bytes {i64 start_block, u32 size, u32 unused = 0} (squashfs_fs.h:477). 512 entries per metadata block (`generic_write_table` M:1820): 512 -> 1 block, 513 -> 2, 1024 -> 2, 1025+ -> 3. Then le64 index array (one offset per block); `fragment_table_start` = offset of that array (M:1853).
- Duplicate tails reuse fragment index/offset (`frag_duplicate`, M:2040-2100) with duplicate checking; not with `-no-duplicates`.

## mksquashfs:-no-tailends
- `always_use_fragments = FALSE`; flag bit5 clear; files >= block size store the tail as a short last block, fragment index 0xFFFFFFFF.

## mksquashfs:-no-duplicates
- `duplicate_checking = FALSE` (M:8127-8128); flag bit6 = `duplicate_checking` (M:8914): default set, clear with this option (also forced off by `-stream`, M:8485). `write_file*` then use `create_non_dup` and compare nothing.

## mksquashfs:-sort
- `-sort file`: second pass after exclude files (M:8670-8680), `read_sort_file` (sort.c) assigns priorities (-32768..32767, sort.c:225) per path pattern; only the ORDER OF FILE DATA in the image changes (higher priority first). Directory entries and inode numbers stay name-sorted. Refused for tar input: BAD_ERROR "Sorting files is unsupported when reading tar files" (M:8672-8674). sort.c internals `unobserved`.

## mksquashfs:-noappend
- `appending = FALSE` (M:8275-8276); default TRUE (M:339). Non-existent destination -> created, appending FALSE (M:8579-8583); `-stream` -> off (M:8576). sqfstar: same (M:7315-7319), has no `-noappend` option, only `-force` (M:7125).
- Existing destination not a valid squashfs and no `-noappend`: `read_super` fails -> "Failed to read existing filesystem - will not overwrite - ABORTING!" `EXIT_MKSQUASHFS` (M:8680-8687). With `-noappend` the file is opened O_TRUNC.

## mksquashfs:append (appending to an existing image)
- Takes comp, block size, flags (noI, noD, noF, noX, noId, no_fragments, always_use_fragments, duplicates, exportable, no_xattrs, comp_opts) from the old superblock (M:8697-8708), ignoring the command line (M:8802-8806).
- `read_filesystem` (read_fs.c, `unobserved` in detail) loads old tables; new data starts at the old `inode_table_start` (`set_pos(bytes)` M:8786): old inode/dir/fragment/id/lookup/xattr tables are overwritten and rewritten at the end in the fixed order of `write_filesystem_tables`. Old root directory/inode data reused (cache setup M:8810-8880). Recovery file written unless `-no-recovery` (M:5781).
- Flags stay the old ones; `inode_no` continues at `inodes+1` (M:8879), `+2` with `-root-becomes` (M:8858). Padding rule unchanged.

## mksquashfs:-keep-as-directory
- `keep_as_directory = TRUE` (M:8281-8282). `dir_scan` (M:3766): `single = !keep_as_directory && source == 1`; single directory source -> `scan_single` (its contents become root); else `scan_encomp` (M:3795ff) builds a root whose entries are the base names of the sources (`getbase`, M:3825). With the option and one source directory D, root has one entry basename(D).

## directory writing (check: directory header count and new header rules)
Path: `dir_scan` -> `do_directory_scans` -> `dir_scan6` (sort, number) -> `dir_scan7` (file data) -> `dir_scan8` (metadata; M:4559-4700): per entry `create_inode` + `add_dir`, then `write_dir` (M:1451) + `create_inode(SQUASHFS_DIR_TYPE)` (M:1525).
- Sorting: `sort_directory` merge sort by `strcmp(name)` (merge_sort.h:77, M:4453): bytewise (unsigned in glibc), upper case before lower.
- Inode numbers (`dir_scan6` M:4458-4488): counter from 1 (M:269); per sorted entry `alloc_inode_no` then recurse into subdirectories (pre-order); hard links keep the first number; root numbered last (`alloc_inode_no(root, root_inode_number)` M:3622) = inode count. Inode table order is post-order (`dir_scan8`: subdirectory fully created before next sibling; root last).
- Basic vs extended: `dir_scan6` computes `byte_count = sum(strlen(name) + 8)` (headers NOT counted); `dir_is_ldir` starts TRUE (M:3473, 3799) and becomes FALSE iff `count < 257 && byte_count < 8192` (M:4482). Extended iff 257+ entries, or byte_count >= 8192, or xattrs (`IS_XATTR`, M:1128). 256 entries stay basic only if name_len+8 sums below 8192 (names up to 23 bytes at 256 entries). SQUASHFS-DIR-032 holds only for short names.
- `add_dir` (M:1379-1449) builds the listing in `dir->buff`:
  - name > 256 bytes truncated to 256 with ERROR "Filename is greater than 256 characters, truncating!" (M:1385-1389); stored size = len-1.
  - New header (12 bytes: u32 count-1, u32 start_block, u32 first inode_number) when ANY: `entry_count == 256` (`scan8_init_dir` sets 256 so the first entry opens a header, M:4533); `start_block != dir->start_block` (entry's inode in a different inode metadata block); `have_dir_header && dir->offset + 8 + size - index_count_offset > 8192`; inode_number difference to header's `> 32767` or `< -32768` (M:1397-1402). +32767 and -32768 stay in the run.
  - Header `count` = entries-1, written when the next header starts or in `write_dir` (M:1424, 1459-1466): 256 entries -> 255.
  - Entry 8 bytes + name: u16 offset (`inode & 0xffff`), s16 inode_number difference, u16 type, u16 size=len-1 (M:1432-1436). Type is the BASIC type 1..7 (`squashfs_type` from `dir_scan8`; `create_inode` upgrades only its local type, M:1121-1150).
  - `write_dir` copies the listing into `directory_data_cache`, flushing each full 8192 bytes through `mangle(.., noI, 0)` (M:1505-1507); no padding, so headers and entries straddle blocks.
  - Inode `file_size = dir_size + 3` (M:1525) with `dir_size` = listing bytes. Empty directory: dir_size 0, no header, no entries, file_size 3, start_block/offset = current directory cache position (M:1481-1482); still written.
  - `start_block` = compressed offset of the metadata block (relative to directory_table_start) where the listing starts; `offset` = offset in it.
- Basic dir inode (type 1, M:1264-1275): u32 start_block, u32 nlink = `directory_count + 2` (SUBDIRECTORY count only), u16 file_size, u16 offset, u32 parent_inode (`get_parent_no` M:1075: root, depth 0 -> `inode_no` = next unassigned = inodes+1; others -> the parent's inode number). Base header (mode, uid idx, gid idx, mtime, inode_number) M:1176-1180.
- Extended dir inode (type 8, M:1225-1262): u32 nlink (same), u32 file_size (>= 2^32 -> BAD_ERROR "directory greater than 2^32-1 bytes!"), u32 start_block, u32 parent_inode, u16 i_count, u16 offset, u32 xattr (0xFFFFFFFF none), then index entries.
- Basic file_size is 16-bit but a basic directory's listing stays below about 8192 + 12 per header + overflow, far under 65535; SQUASHFS-DIR-005 (file_size 65535 basic) is not producible by mksquashfs. A listing over 65532 bytes uses the extended inode with 32-bit file_size (extended is chosen already at byte_count >= 8192).
- Hard links: later entries for the same inode reuse `dir_ent->inode->inode` (`dir_scan8` else branch ~M:4660-4690): same number difference and (block, offset). Regular files with nlink > 1 become type 9 (M:1124-1127).

## DIRIDX (check: extended directory index entries)
- Created in `add_dir` only in the new-header branch when `have_dir_header && dir->offset + 8 + size - dir->index_count_offset > 8192` (M:1406-1421): `cached_dir_index` {index = `dir->offset` (listing byte position where the new header goes, headers included), size = first entry's name_len-1, name = that entry's name}; `i_size += 12 + name_len`; `index_count_offset = dir->offset`. The first header (index 0) has no entry; roughly one entry per 8192 listing bytes, not per header and not per absolute metadata-block crossing.
- `start_block` filled in `write_dir` (M:1483-1495): `index = 8192 - directory_offset`; each index entry with `index.index < index` gets `start_block = directory_bytes` (compressed offset of the block being filled); after each flushed full block `index += 8192`. So start_block = compressed offset of the directory metadata block (relative to directory_table_start) that holds the header; `index` = listing offset from listing start. A header may be indexed although it does not cross an absolute block boundary (condition uses run offset).
- Inode: `i_count`; each index 12 bytes {u32 index, u32 start_block, u32 size} + `size+1` name bytes, no NUL (M:1248-1255). Inode size = 40 + sum(12 + name_len) (`get_inode(sizeof(*dir) + i_size)` M:1236); it may straddle inode metadata blocks.
- i_count 0 on an extended inode occurs for 257+ entries (or xattrs) with listing under the 8192 step (SQUASHFS-DIR-008, SQUASHFS-DIRIDX-012). i_count 0 with a long listing (SQUASHFS-DIRIDX-002) and i_count 65535 (SQUASHFS-DIRIDX-010) are not producible. No guard on the u16 i_count.
- Index name size field: len-1: 0 for a 1-byte name, 255 for 256 bytes.

## NAME checks
- 257+ byte name: truncated to 256 (M:1385-1389). Linux names are limited to 255, so 256/257-byte names need pseudo definitions (`-p`/`-pf`, pseudo.c) or tar input (sqfstar): whether those refuse earlier is `unobserved`.
- Sort: bytewise strcmp, see above. `/` and NUL cannot occur from the filesystem. `.`/`..` skipped by the source scan.
- Duplicate names only through pseudo files or appending (`add_old_root_entry` M:395, 5342; `unobserved` in detail).
- With 256-byte names each entry is 264 bytes, so an index point every ~31 entries.

## META checks
- Inode/directory metadata path: cache; each full 8192 bytes -> `mangle(.., noI, 0)` (`get_inode` M:660-675, `write_dir` M:1505, final partial block `write_inodes` M:838-850 / `write_directories` M:870-890); output [u16 header][payload]; header = compressed length (bit15 clear) or `0x8000 | len`, len 1..8192 (M:635-641). Full raw block 0xA000. Blocks contiguous without gaps; each table written in one `write_destination` (M:852, 890).
- Structures straddle blocks freely (inodes, headers, entries, any offset including 8191 and the last 1..7 bytes); an entry ending exactly at 8192 -> next starts at offset 0. Reference `start_block<<16 | offset` (compressed block offset, offset < 8192).
- `generic_write_table` (M:1820-1868) for fragment, lookup, id, xattr id: 8192-byte pieces, each `mangle(.., uncompressed)` with header, consecutive; records offsets in `list[]`; then `length2` extra bytes (xattr header 16 bytes); then the le64 `list[]`; returns the position after the metadata blocks (start of `buffer2` or of the index array). Last block partial.
- Flags and coverage: see -noI/-noId/-noD/-noF/-noX. Mixed images (flag clear, some blocks raw) are normal.
- Never compressed: options block (0x8000|size), le64 index arrays, xattr table header, superblock.
- Data block size word: compressed size, or `len | 1<<24` raw; hole = 0 (all-zero block, sparse default on, `-no-sparse` off); file inode is type 9 with `sparse` only when st_blocks*512 < size (M:3142, M:1124-1127); an all-zero tail is also a 0 entry, not a fragment (process_fragments.c:280-291).

## base: mksquashfs defaults
Image: `mksquashfs src out -noappend` (gzip, block 131072, exports on, no xattrs, no -nopad), small tree (dir with a few small files). File order:
1. Superblock at 0, 96 bytes, uncompressed, written last in time (`write_superblock` M:5959; with -stream at the end). Fields: magic 0x73717368, inodes, mkfs_time, block_size 131072, fragments, compression 1, block_log 17, flags (default 0xC0 = DUPLICATE | EXPORTABLE; plus bits per options), no_ids, major 4, minor 0, root_inode (block<<16|offset), bytes_used = `get_dpos()` before padding (M:5946), id_table_start, xattr_id_table_start (-1 none), inode_table_start, directory_table_start, fragment_table_start, lookup_table_start (M:5930-5950, 8905-8925).
2. Compression options block at 96 only when non-default (gzip default: none): `2 + size` bytes, header 0x8000|size. Data starts at 96 (+ that).
3. Data area: file data blocks in read order (sorted directory order depth-first unless `-sort`), no alignment; fragment blocks interleaved as completed; last partial fragment block at the end. Small files live in one fragment block in file order.
4. Inode table at `inode_table_start`: metadata blocks, compressed (unless -noI).
5. Directory table, directly after.
6. Fragment table: 16-byte entries, 512 per metadata block, then le64 index array; `fragment_table_start` = index array offset (M:1853). Written even with 0 fragments (zero length, start = current position).
7. Lookup (export) table (mksquashfs `exportable = TRUE` M:105; sqfstar FALSE M:6694): le64 inode refs by inode number-1, 1024 per block, then index array; `lookup_table_start` = index array offset; `-no-exports` -> -1, flag bit7 clear (M:5937-5938).
8. Id table: u32 ids in first-use order (uid and gid share it, `get_uid`/`get_guid` M:840-880), 1024 per block, then index array; `id_table_start` = index array offset; `no_ids` = count.
9. Xattr table (only with xattrs): xattr data blocks; then xattr-id metadata blocks (16 bytes/entry); 16-byte header {u64 xattr_table_start, u32 xattr_ids, u32 unused} (xattr.c:372-377); then index array; `xattr_id_table_start` = header offset. None: -1.
10. Padding: file truncated to `start_offset + get_dpos()` (M:8934), then zero-filled to a multiple of 4096 unless `-nopad` (M:8946-8949). File length = ceil(bytes_used/4096)*4096; `bytes_used` excludes padding; `-nopad` -> length = bytes_used.
Table write order (M:5930): inodes, directories, fragment table, lookup table, id table, xattrs. Inode table order post-order, root inode last; directory table same (subdirectories before parents, root listing last).

## base: mksquashfs uncompressed metadata
Options `-noI -noD -noF -noX` (= `-no-compression`), optionally `-noId`.
- Uncompressed by option: inode table, directory table, lookup table, id table (-noI, or -noId alone for only the id table), fragment table and fragment blocks (-noF), xattr data and xattr id table (-noX), data blocks (-noD).
- Flags: NOI bit0, NOD bit1, NOF bit3, NOX bit8; NOID bit11 only for -noId without -noI.
- Metadata headers 0x8000|len (full 0xA000).
- Cannot be stored compressed / never compressed: options block (always 0x8000|size), le64 index arrays, xattr table header, superblock. No -no* option changes the options block or superblock.
- Layout otherwise identical; tables larger, offsets recomputed.

## base: sqfstar defaults
`sqfstar out < in.tar`: differs from mksquashfs (M:6685-6700, 7400-7500): `exportable = FALSE` (no export table, lookup_table_start -1, flag bit7 clear), `always_use_fragments = TRUE` (flag bit5 set), same table order and padding. Any existing destination without `-force` is refused (M:7347-7353). `-sort`, `-keep-as-directory` are not parsed by sqfstar; `-exports` turns the export table on (M:6906).

Notation: `M` = squashfs-tools 4.7.5 `squashfs-tools/mksquashfs.c`; other files by name. Line numbers marked `~` are approximate (± a few lines). sqfstar is the same binary source (`sqfstar()` M:6550, main M:7517).

## mksquashfs:-exports
## mksquashfs:-no-exports
## check: export table
- Default `exportable = TRUE` (M:105). sqfstar sets `exportable = FALSE` first (M:6694; comment M:6690). `-exports` sets TRUE (sqfstar M:6906, main M:8011). `-no-exports` sets FALSE only in main's parser (M:8013); sqfstar's parser has no such branch, so `-no-exports` is refused as an invalid option (M:7143).
- Flag: `SQUASHFS_MKFLAGS(..., exportable, ...)` puts it in bit 7 (squashfs_fs.h:113-118); written to `sBlk.flags` (M:7459 sqfstar, M:8914 main).
- `write_filesystem_tables` (M:5930): `lookup_table_start = exportable ? write_inode_lookup_table() : SQUASHFS_INVALID_BLK` (M:5937; invalid = 0xFFFFFFFFFFFFFFFF).
- `write_inode_lookup_table` (M:5489): `lookup_bytes = inode_count * 8` (squashfs_fs.h:195); entry `[inode_number-1]` = inode reference `(meta_block_offset << 16) | offset` of every inode; inodes with number 0 (orphans of an empty action) skipped (M:5505-5512). If `inode_count == sinode_count` (nothing added when appending) the table read from the old image is reused (M:5493).
- Written by `generic_write_table(lookup_bytes, table, 0, NULL, noI)` (M:5522, body M:1820-1862): 8192-byte metadata blocks, each 2-byte header (bit 15 = stored uncompressed, `mangle`) + data, then an array of u64 absolute offsets of those blocks. The returned value, which goes in the superblock, is the offset of that offset array, not of the first block.
- On-disk order after the data/fragment blocks: inode table, directory table, fragment table, export (lookup) table, id table, xattr tables (M:5934-5940; squashfs-tools-ng:doc/format.adoc:70). `bytes_used = get_dpos()` (M:5945).
- Append: `exportable` is replaced by the old superblock flag (M:8706) so the options are ignored (message M:8803-8806).

## mksquashfs:-nopad
- `nopad` default FALSE (M:198), set by `-nopad` (sqfstar M:7113, main M:8259).
- `bytes_used` is taken before padding (M:5945). File is truncated to `start_offset + get_dpos()` then, if `!nopad && (get_dpos() & 4095)`, zero bytes are written up to the next 4096 boundary (M:7491-7495; main same, M:~8945). So file length = bytes_used rounded up to 4096 unless -nopad, and `bytes_used` does not include the pad.
- Streaming output: the superblock is written at `nopad ? get_dpos() : roundup4096(get_dpos())` (M:5964) instead of offset 0 (`SQUASHFS_START` 0, squashfs_fs.h:34).

## mksquashfs:-mkfs-time
- Alias `-fstime`. Parse M:6729-6743 (sqfstar), M:7766-7780 (main): value `inode` -> `mkfs_inode_opt`; else `parse_num_unsigned` or `exec_date` date string; sets `mkfs_time_opt`, `clamping = FALSE`. Missing/invalid value -> option-help error. `mkfs_time` is `unsigned int` (M:135).
- Superblock `mkfs_time` (M:7462-7467; main M:~8920): `mkfs_time_opt` -> value; else `mkfs_inode_opt` -> `inode_time_latest` (latest mtime among all inodes incl. root; M:3613-3617, 4472); else `time(NULL)`.
- Guards: `mkfs_time_opt && mkfs_inode_opt && !clamping` -> BAD_ERROR "Cannot specify both mkfs-time <timestamp> and mkfs-time inode" (M:7159). `-repro` + numeric -mkfs-time -> BAD_ERROR (M:7185); `-repro` sets `mkfs_inode_opt` (M:7188). `-repro-time T` sets `mkfs_time = inode_time = T` (M:7213-7214), errors if `-mkfs-time inode`, `-inode-time inode`, a different -mkfs-time/-inode-time, or SOURCE_DATE_EPOCH is also given (M:7195-7211).
- SOURCE_DATE_EPOCH: refused if -mkfs-time/-all-time already given (M:6206); else sets `inode_time = mkfs_time = value`, both `_opt` TRUE, with `clamping` TRUE (M:6216-6217).

## mksquashfs:-all-time
## mksquashfs:-inode-time
## check: inode mtime
- Parse M:6744-6760 / M:7781-7797: `inode` -> `inode_inode_opt`; else number/date -> `inode_time`, `inode_time_opt`, `clamping = FALSE`. Both a number and `inode` -> BAD_ERROR (M:7168).
- `get_time(orig)` (M:1079-1100), used for every inode (`base->mtime = get_time(buf->st_mtime)`, M:~1199): if `orig != -1` keep it; else (inode fabricated without a time) `inode_time_latest` when mkfs/root/inode "inode" options set, else `time(NULL)`; `inode_inode_opt` forces `inode_time_latest`; `inode_time_opt`: with `clamping` `min(ts, inode_time)`, otherwise `ts = inode_time`. Value is u32 in the inode.
- mtime < 0 with a defined time is rounded to 0 with a one-time warning (`lookup_inode4`, M:3335-3350; tar path tar.c:353-366). Inodes with no time (implicit pseudo directories, `have_time` FALSE) get -1 (M:3351) and so do not count for `inode_time_latest`.

## mksquashfs:-root-time
## mksquashfs:-root-mode
## mksquashfs:-root-uid
## mksquashfs:-root-gid
- Parse: `-root-mode` M:6776 (symbolic or octal via `parse_mode`), `-root-uid` M:6784 and `-root-gid` M:6795 (number or name, out of range -> error), `-root-time` M:6816 (`inode` -> `root_inode_opt`), main M:7813-7864. Number and `inode` together for -root-time -> BAD_ERROR (M:7175).
- Effect, source directory root (`dir_scan`, M:3680-3705): if `global_dir_mode_opt` the mode changes only when `pseudo_override`; else if `root_mode_opt` `mode_execute(root_mode, st_mode)` (relative to the source dir's own mode); `root_uid/gid` replace st_uid/gid; `root_time` replaces st_mtime and the inode is looked up with `have_time = root_time_opt` (M:3757). Same overrides for no-source root (M:5155-5186) and pseudo root (M:5250-5263).
- `-root-time inode`: root mtime = `inode_time_latest` (M:3619-3620).
- sqfstar fabricates the root (tar.c `process_tar_file` end): mode `0777 | S_IFDIR`, uid `root_uid` else `getuid()`, gid `root_gid` else `getgid()`, mtime `root_time` if given (else -1 -> `get_time` rule), `dummy_root_dir = TRUE`; a tar `./` entry does not set root attributes (names are stripped of leading `./`, tar.c:268).
- `-default-mode/-default-uid/-default-gid` also set root_* (M:6835-6860).
- Root inode number: `alloc_inode_no(root, root_inode_number)` (M:3622); `root_inode_number` is 0 unless appending/-root-becomes, so root = `inode_no++` after all others (children are numbered in `dir_scan6`, M:4458-4480, per sorted directory, entry before its sub-tree). Superblock `inodes = inode_count`, `root_inode` = reference of root inode.

## mksquashfs:-all-root
## mksquashfs:-force-uid
## mksquashfs:-force-gid
## mksquashfs:-force-file-mode
## mksquashfs:-force-dir-mode
## check: id table lookup
- `-all-root` (alias `-root-owned`): `global_uid = global_gid = 0`, both `_opt` TRUE (M:8143-8146, sqfstar M:6997). `-force-uid/-gid`: number or name (`get_uid_from_arg`); out of range -> "uid out of range" help error (M:8163-8185). `-force-file-mode/-force-dir-mode`: `parse_mode` (M:8147-8162).
- `create_inode` (M:1150-1195): `uid = global_uid` only if `!pseudo_override && global_uid_opt`, else `st_uid`; same for gid; mode for non-dir types `mode_execute(global_file_mode, st_mode)` if `!pseudo_override && global_file_mode_opt`, dirs with `global_dir_mode`. With `-pseudo-override` (M:7039) the globals instead override pseudo-definition attributes and root (M:3692-3695 area), not real files.
- Written: `base->uid = get_uid(uid)`, `base->guid = get_guid(gid)` (M:1197-1198): INDEXES into the id table. `get_uid` (M:962): hash lookup else `create_id` (index = `id_count++`); at `id_count == SQUASHFS_IDS` (65536) BAD_ERROR "Out of uids!" (gid: "Out of gids!") (M:967, 986). One table shared by uid and gid; order = order of first `create_inode`, which is dir_scan8 order (a directory's content before the directory inode itself; root last).
- `-uid-gid-offset N`: added to every id when writing, error if > 2^32-1 (`check_id_table_offset` M:~895-915, BAD_ERROR at M:7473).
- `write_id_table` (M:919): `id_bytes = id_count*4`, u32 LE values, `generic_write_table(id_bytes, p, 0, NULL, noI || noId)` (M:931) -> metadata blocks + u64 offset array; superblock `no_ids = id_count` (u16), `id_table_start` = offset of the offset array (M:5933, 5939).
- `-noI` implies uncompressed ids: when both given `noId` is reset to FALSE (M:7221-7222, 8445-8446), so flag NOID (bit 11) is set only for `-noId` alone; `-noI` sets bit 0 only.
- Inode mode field: `SQUASHFS_MODE(mode)` = permission bits only (low 12).

## check: inode type basic vs extended
All in `create_inode` (M:1104-1160); `xattr = read_xattrs(dir_ent, type)` first (M:1112); `IS_XATTR(a)` is `a != 0xFFFFFFFF` (xattr.h:40).
- FILE (2) becomes LREG (9) if `nlink > 1`, or `byte_size >= 2^32`, or `start_block >= 2^32`, or `sparse != 0`, or xattr present (M:1118-1123). Basic header: file_size u32, start_block u32, fragment u32, offset u32 + u32 block list. Extended adds nlink u32, u64 file_size, u64 start_block, u64 sparse, u32 xattr; `sparse` clamped to `byte_size-1` if `>= byte_size` (M:~1235).
- DIR (1) becomes LDIR (8) if `dir_info->dir_is_ldir` or xattr (M:1125-1128). `dir_is_ldir` starts TRUE and is cleared in `dir_scan6` only when `count < 257 && byte_count < 8192` (M:4488); LDIR adds i_count + index entries; size >= 2^32 -> BAD_ERROR (M:~1251). Dir nlink = sub-directory count + 2; parent_inode = parent's inode number (root: `inode_no`).
- SYMLINK 3->10, BLKDEV 4->11, CHRDEV 5->12, FIFO 6->13, SOCKET 7->14 only when xattr present (M:1129-1146). Hard-link count `nlink > 1` does NOT force the extended form for these (basic headers have nlink). 
- `nlink` comes from `lookup_inode4` (M:3327-3380): a non-directory whose `struct stat` (atime zeroed) memcmp-equals an existing inode_info increments `nlink` and shares the inode; disabled by `-no-hardlinks` (M:3360). Hard links share one inode and inode number; the second name reuses `dir_ent->inode->inode` (M:~4670-4700).
- The type placed in the directory entry (`add_dir`) is the BASIC type (`squashfs_type` set in dir_scan8 before conversion, M:4580-4660).

## check: file blocks, fragment and sparse
- `dir_scan7` (M:4490) -> `write_file` (M:3183): `file_size == -1` process pseudo; `0` -> `write_file_empty` (size 0, start 0, empty fragment = 0xFFFFFFFF, no blocks); `fragment && c_byte` -> `write_file_frag` (whole file in a fragment); else `write_file_blocks` (M:3079).
- Fragment decision (`is_fragment`, reader.c:149-163): `!no_fragments && file_size && (file_size < block_size || (always_use_fragments && file_size & (block_size-1)))`, also requires `noF` same as global and no alignment. mksquashfs default `always_use_fragments = FALSE` (tail only if file < block size); `-tailends/-always-use-fragments` TRUE; `-no-tailends` FALSE (M:6994, 8133-8137). sqfstar default TRUE (M:6700).
- Block list entry u32 = on-disk size, bit 24 (`SQUASHFS_COMPRESSED_BIT_BLOCK`) set when stored uncompressed; a sparse block = 0 (M:3103-3115). The fragment tail has no list entry: once a fragment buffer arrives `blocks = read_size >> block_log` (M:3101-3105).
- `-no-sparse`: `sparse_files = FALSE` (M:6900, 8005), not stored in the superblock. `sparse_files` is used in two places: reader (reader.c:313) `sparse = sparse_files && st_blocks*512 < st_size` then `lseek(SEEK_DATA)` finds holes and whole-block holes are queued by `set_sparse(count)` (reader.c:329-360); and the deflator (M:2721) `if(sparse_files && all_zero(block))` marks any all-zero block sparse (list entry 0, no data). So with `-no-sparse` zero blocks are compressed and stored.
- Extended-inode `sparse` = `count * block size` summed over sparse blocks (M:3112); reset to 0 when the source says it is not sparse: `if(sparse && (st_blocks << 9) >= read_size) sparse = 0` (M:3140). A non-zero `sparse` forces LREG. A file whose last block is all zero: that block is handled by the same deflator rule (an all-zero tail or small file also becomes a 0 entry, not a fragment: process_fragments.c:280-291).
- File size >= 2^32: LREG with u64 file_size; `start_block` is u32 in basic form.
- Pseudo `R` (data from a pseudo file): `st_size = length`, `st_blocks` set only if not sparse (M:4214-4218).
- `unobserved`: `st_blocks` of tar members (sqfstar builds the stat in tar.c); if 0 every all-zero block makes `sparse != 0` and the inode LREG; Phase 2 to confirm.

## mksquashfs:-no-duplicates
- `duplicate_checking = FALSE` (M:6988, 8127); flag bit 6 `SQUASHFS_DUPLICATES` = `duplicate_checking << 6` (squashfs_fs.h:113), so the bit is SET normally and CLEAR with the option (also forced off when streaming, M:7261).
- Normally `write_file_blocks` -> `pre_duplicate` (M:2110-2150: block count + first block hash) -> `write_file_blocks_dup` (M:2962) which re-reads and compares, then reuses the earlier `start_block` and block list; fragment tails via `frag_duplicate` (M:2847, 2923). Duplicate files get their own inode (different inode numbers) sharing data. Empty files never dedup (`add_file`, M:2032). `add_non_dup` records the file in hashes; without checking `create_non_dup` (M:3147).
- `dir_scan8` frees file info right away when `duplicate_checking == FALSE` (M:4585); with tar + `-no-hardlinks` it keeps it for copies (M:4586).
- Append: taken from the old flags (M:8705).

## mksquashfs:-no-sparse
- See "check: file blocks, fragment and sparse". sqfstar: tar GNU/pax sparse members are expanded to zeros by `read_sparse_block` (tar.c:637-710) and the deflator all-zero test then applies as above; `-no-sparse` has the same effect.

## check: DEV inode
- `create_inode` BLKDEV/CHRDEV (M:1262-1300): `major(st_rdev)`/`minor(st_rdev)`; major > 0xfff -> ERROR "Major .. out of range .. truncating" and `&= 0xfff`; minor > 0xfffff likewise `&= 0xfffff`. `rdev = (major << 8) | (minor & 0xff) | ((minor & ~0xff) << 12)` (u32). Inode = base + nlink u32 + rdev u32; extended adds xattr u32.
- Pseudo `b|c mode uid gid major minor` (`B|C time ...`): major > 0xfff or minor > 0xfffff -> ERROR "out of range", definition dropped (pseudo.c:704-712, 953-961); stored as `makedev(major, minor)` (M:4209).
- sqfstar tar device (tar.c:1566-1589): header major/minor read as octal; `rdev = (major << 8) | (minor & 0xff) | ((minor & ~0xff) << 12)` stored as `st_rdev`; no 0xfff/0xfffff truncation; conversion failure -> "Failed to read device major/minor". Only tar types CHAR/BLOCK (tar.c:1363-1368). Then `create_inode` applies `major()`/`minor()` to this already-encoded value: that encoding matches the C library's dev_t for major <= 0xfff and minor <= 0xfffff, so those round-trip; larger values are `unobserved` (Phase 2).
- Hard-linked devices: nlink > 1 in the basic form.

## check: IPC inode
- FIFO (6) / SOCKET (7): pseudo `i mode uid gid [s|f]` (`I` with time): other ipc_type -> ERROR "Ipc_type should be s or f" (pseudo.c:723, 972); `s` -> S_IFSOCK, `f` -> S_IFIFO. Real source FIFOs/sockets get types 6/7 (dir_scan8 M:4620-4640). Header = base + nlink u32; extended (13/14) adds xattr u32 (M:1312-1330).
- sqfstar: tar has only a FIFO type (tar.c:1370); sockets only via `-p` pseudo.

## check: SYMLINK inode
- Real symlink: `lookup_inode3` copies the readlink text into the inode_info; header nlink u32, `symlink_size` u32 = strlen, then target bytes (no NUL); extended appends u32 xattr after the target (M:1301-1325). Targets up to 65535 bytes (readlink buffer 65536; `byte == 65536` -> "greater than 65535 bytes", skipped, M:4247-4252; pseudo `s` limit pseudo.c:764, 998).
- Pseudo `s mode uid gid target` / `S time ...`: mode forced `0777 | S_IFLNK` (pseudo.c:854-856); `lookup_inode4(..., symlink, strlen+1, have_time)` (M:4232-4238).
- Pseudo `l`/`h filename`, `L pseudo_filename`: hard links (pseudo.c:406-565): directories refused ("cannot be hardlinked to"), the destination file refused, missing file refused; the inode_info is looked up from the target's stat so `nlink` increments and the inode is shared (M:4254-4262); a link to a symlink stores a symlink inode (M:4240-4256).
- sqfstar: tar symlink: `st_mode = 0777 | S_IFLNK`, target from header.link (100 bytes), GNU long link or pax `linkpath` (tar.c:1590-1600, 998). Tar hard link (type '1'): `process_tar_file` resolves `lookup_pathname(root_dir, link)`; missing target -> ERROR "Could not resolve hardlink" entry dropped; directory target -> dropped; else `link->nlink++` (or `copy_inode` under `-no-hardlinks`) (tar.c:~1700-1740, 555-560). A hard-linked regular file thus becomes LREG with nlink 2; symlink/dev/ipc keep basic forms with nlink.

## mksquashfs:-p
## mksquashfs:-pf
## mksquashfs:-pd
## mksquashfs:-pseudo-override
- `-p def` and `-pf file` (sqfstar M:6882-6896, main M:7979-7990), `-pd dir`; definition table pseudo.c:59-79: `d|m mode uid gid`, `b|c mode uid gid major minor`, `f mode uid gid command`, `s mode uid gid symlink`, `i mode uid gid [s|f]`, `x name=value`, `h|l filename`, `L pseudo_filename`, extended with a leading time: `D M B C F S I`, and `R time mode uid gid length offset sparse`.
- Each definition gets a unique `st_ino` (`pseudo_ino++` from 1, pseudo.c:~866) and `st_dev = 0`, so two pseudo nodes never merge as hard links unless defined with `l`/`L`. Mode octal (`%o`, > 07777 -> "Mode out of range"); uid/gid number or name, out of range -> error. Original defs have `mtime = -1` (pseudo.c:~1098), extended ones take the given time (`M:4191`, `buf.st_mtime`).
- Conflicts with existing names produce "already exists ... Ignoring" messages (pseudo.c:141-235); `m|M` modify an existing source file's mode/uid/gid(/time) (M:4166-4192); a missing parent is created only from `-pd`/`-pseudo-dir` attributes, else BAD_ERROR "does not exist in filesystem" (M:4133-4155).
- Files must be regular/dev etc. created via `lookup_inode_flag2(&buf, pseudo_dev, st_mtime != -1)` (M:4231-4264).
- `-pseudo-override`: global -force-/-all-root values override pseudo-defined attributes (M:7039; root M:3692-3697).

## mksquashfs:-xattrs
## mksquashfs:-no-xattrs
## mksquashfs:-xattrs-exclude
## mksquashfs:-xattrs-include
## mksquashfs:-xattrs-add
- Default `no_xattrs = XATTR_DEF` (M:179): 0 when built with `XATTR_DEFAULT` (xattr.h:238-245; Makefile:132,233 default 1). Flag bit 9 NO_XATTRS = `no_xattrs << 9`; bit 8 = noX (`-noX` / `-no-compression` store the xattr table uncompressed).
- `-no-xattrs` (M:8210): refused ("should not be used in combination with -xattrs-* options") if an include/exclude regex or an `-xattrs-add` was already seen, else `no_xattrs = TRUE`. `-xattrs` -> FALSE (exit 1 if build lacks xattr support). `-xattrs-exclude/-include/-add` need an argument (else help error), compile the regex (`xattr_regex`), and set `no_xattrs = FALSE` (M:8216-8257); a later `-no-xattrs` after them is the refused case.
- `read_xattrs(dir_ent, type)` (xattr.c ~455): returns 0xFFFFFFFF if `no_xattrs` or `inode->root_entry`. Sources: tar member xattrs (`read_xattrs_from_tarfile`), else for real files `read_xattrs_from_system` (not for dummy root or pseudo inodes); then the sorted-merged lists of global `-xattrs-add`, pseudo `x` definitions and add-actions.
- `read_xattrs_from_system` (xattr_system.c:48-175): `llistxattr`; size <= 0 returns 0 (errors other than ENOTSUP print "Ignoring"); filters in order: exclude actions, `-xattrs-exclude` (match -> skip), include actions, `-xattrs-include` (no match -> skip); unknown prefix -> ERROR "Unrecognised xattr prefix", skipped; `lgetxattr` failure -> ERROR and all xattrs of that file dropped. tar: same regexes (tar_xattr.c:58-72).
- Prefixes stored: only `user.`=0, `trusted.`=1, `security.`=2 (read_xattrs.c:61-66; squashfs_fs.h:137-139). Anything else (e.g. `system.posix_acl_access`) is skipped. `user.` entries are dropped for inodes other than regular file and directory. Stored name excludes the prefix. Duplicate full name on one inode -> BAD_ERROR "Duplicate xattr name".
- `-xattrs-add name=value` (`xattr_parse`, xattr.c ~940-1060): no `=`, empty name, empty value, unknown prefix -> error, exit(1). Value format by first two characters: `0s/0S` base64, `0x/0X` hex, `0t/0T` text with `\ooo` octal escapes, `0b/0B` literal; otherwise literal; a 1-byte value is always literal; nothing after a format prefix -> error.
- Layout (`generate_xattrs`, xattr.c ~455-520): whole-list dedup via `check_id_dupl` (checksum over names and values; identical lists reuse the id). Values larger than `XATTR_INLINE_MAX = 128` go out of line (type |= `XATTR_VALUE_OOL` 256); if the list exceeds `XATTR_TARGET_MAX = 65536` the threshold halves (down to `XATTR_VALUE_OOL_SIZE` = 8) (xattr.h:30-38). Values >= 8 bytes are deduplicated (`check_value_dupl`) against earlier OOL values. OOL values are appended first as `{vsize u32, data}` records in the xattr metadata stream, then the id's list: per entry `{type u16, size u16, name}` + `{vsize u32, data}`; an OOL entry has vsize 8 and an 8-byte reference `(block_offset << 16) | offset_in_block`.
- id table entry (16 bytes): `{xattr u64 ref to list start, count u32, size u32}` where size = sum(len(full name) + 1 + vsize) (`get_xattr_id`). Inode's `xattr` = index in that table; only extended inode forms carry it.
- `write_xattrs` (xattr.c:328): no ids -> `xattr_id_table_start = 0xFFFFFFFFFFFFFFFF`; else compressed (unless -noX) 8192-byte metadata blocks of values+lists are written first, then `generic_write_table(ids*16, xattr_id_table, sizeof(header), &header, noX)`: id-table metadata blocks, then the header `{xattr_table_start u64, xattr_ids u32, unused u32}`, then the u64 offset array. The superblock's `xattr_id_table_start` is the offset of that header (value returned by `generic_write_table` = `start_bytes`, M:1851-1857 region).
- Append: `get_xattrs` / `save_xattrs` (xattr.c:695, 742) read the old table into the cache so it is rewritten with the new data.

## mksquashfs:append (what is rewritten)
- Existing destination without `-noappend`: `read_super` (M:8680) loads flags and block size, replacing `noI,noD,noF,noX,noId,no_fragments,always_use_fragments,duplicate_checking,exportable,no_xattrs,comp_opts` (M:8697-8708); related options are ignored with a message (M:8803-8806).
- `read_filesystem` reloads inode/directory tables, fragment table and export table (M:8781); id table preserved and extended by `create_id`; new data starts at the old `inode_table_start` (`set_pos(bytes)`), the old root directory is rewritten; `write_filesystem_tables` rewrites ALL tables (inode, directory, fragment, lookup (if exportable), id, xattr) after the new data; `inodes`, `mkfs_time` (same rule as above), `bytes_used` are recomputed; padding rules as -nopad. Old tables are overwritten (read_fs.c read_filesystem returns inode_table_start). (Detailed append behaviour is also in the pilot's `mksquashfs:append` section.)

## sqfstar vs mksquashfs (tar stream)
- Defaults: `exportable = FALSE`, `always_use_fragments = TRUE` (M:6694-6700). `-sort` refused for tar (BAD_ERROR, M:~8662). `-no-hardlinks` (M:6713) keeps copies of linked files; `-numeric-owner` sets `numeric_owner` (M:6703-6704).
- Member types: regular ('0', '\0', '7'), dir, symlink, hard link, char, block, fifo, GNU sparse (old GNU, pax 0.x/1.0 maps validated with `check_sparse_map`, `st_size` becomes realsize) (tar.c:1018-1040, 1160, ~1650); others -> "Unhandled tar type ... ignoring" (tar.c:1422).
- owner: numeric uid/gid from header or pax, or looked up from uname/gname (unless numeric-owner) (tar.c:1480-1560); mode = header mode; mtime from header or pax `mtime` (fraction ignored) (tar.c:930-940, 1450).
- Pax xattrs: `LIBARCHIVE.xattr.<name>` base64-decoded, `SCHILY.xattr.<name>` raw (tar.c:998-1001); same prefix rules; if both flavours define a name the first wins (tar_xattr.c:50-53).
- All tar inodes live in hash bucket 0 (tar.c:393), so hard links exist only through tar hard-link entries.
- Missing root: fabricated (see -root-*).


## option check 2026-12
Rules missing or incomplete above (source root as in the header).
- sqfstar options precede the destination; words after the destination are exclude patterns (also `-ef`). It has no `-e`, `-noappend`, `-no-exports`, `-always-use-fragments`, `-tailends`, `-no-recovery`, `-sort`, `-keep-as-directory`, `-action`; any of these is an invalid option (exit). It has `-force`, `-exports`, `-no-tailends`. `squashfs-tools:squashfs-tools/mksquashfs.c:6702` `squashfs-tools:squashfs-tools/mksquashfs.c:7125` `squashfs-tools:squashfs-tools/mksquashfs.c:7143` `squashfs-tools:squashfs-tools/mksquashfs.c:7392`
- mksquashfs `-comp` is pre-scanned, so `-X` options may come before it; the same name twice is accepted, two different names exit. sqfstar needs `-comp` before every `-X` and refuses any second `-comp`, even identical. `squashfs-tools:squashfs-tools/mksquashfs.c:7618` `squashfs-tools:squashfs-tools/mksquashfs.c:6654` `squashfs-tools:squashfs-tools/mksquashfs.c:6662`
- Integer compressor values are read with `atoi`: trailing text is ignored (`6abc` is 6). `squashfs-tools:squashfs-tools/gzip_wrapper.c:78` `squashfs-tools:squashfs-tools/zstd_wrapper.c:60` `squashfs-tools:squashfs-tools/lzo_wrapper.c:97`
- `-no-xattrs` after `-xattrs-exclude/-include/-add` is refused; before them it is accepted and the later option turns xattrs back on. `squashfs-tools:squashfs-tools/mksquashfs.c:8210` `squashfs-tools:squashfs-tools/mksquashfs.c:8216`
- `-offset N` shifts the image by N bytes. On a regular file without appending the destination is opened O_TRUNC, so anything already in front of the offset is destroyed. `squashfs-tools:squashfs-tools/mksquashfs.c:8628` `squashfs-tools:squashfs-tools/mksquashfs.c:7364` `squashfs-tools:squashfs-tools/mksquashfs.c:729`
- `-all-time` is the same as `-inode-time`: sets every inode time, not the superblock mkfs_time. `squashfs-tools:squashfs-tools/mksquashfs.c:7781` `squashfs-tools:squashfs-tools/mksquashfs.c:6744`
- `-inode-time N` overrides every inode, including the root even when `-root-time` is given. `squashfs-tools:squashfs-tools/mksquashfs.c:1079` `squashfs-tools:squashfs-tools/mksquashfs.c:1179`
- `-force-dir-mode` makes `-root-mode` ignored (unless `-pseudo-override` in the directory-source path). `squashfs-tools:squashfs-tools/mksquashfs.c:3686` `squashfs-tools:squashfs-tools/mksquashfs.c:3734` `squashfs-tools:squashfs-tools/mksquashfs.c:5250`
- `-all-root`/`-force-uid`/`-force-gid` also override `-root-uid`/`-root-gid`. `squashfs-tools:squashfs-tools/mksquashfs.c:1165`
- sqfstar root: mode 0777 (`-root-mode` applied), builder's uid/gid unless `-root-uid/-gid`, time now unless `-root-time`; force-* reach the root only through the normal inode write (force ids) or with `-pseudo-override` (dir mode). `squashfs-tools:squashfs-tools/tar.c:1807` `squashfs-tools:squashfs-tools/mksquashfs.c:1165`
- sqfstar ignores the tar's `./` entry (empty name after stripping), so the root never takes the archive's root mode, owner, time or xattrs. `squashfs-tools:squashfs-tools/tar.c:1445` `squashfs-tools:squashfs-tools/tar.c:268`
- Names over 256 bytes are truncated to 256 on write; neither pseudo nor tar parsing checks length first. `squashfs-tools:squashfs-tools/mksquashfs.c:1385` `squashfs-tools:squashfs-tools/pseudo.c:1156` `squashfs-tools:squashfs-tools/tar.c:461`
- `-action 'align(N)@...'` (regular files): N is a power of two up to 64 MiB, K/M suffixes allowed; aligned files never use fragments, so small ones get a data block of their own. `squashfs-tools:squashfs-tools/action.c:2053` `squashfs-tools:squashfs-tools/action.c:3358` `squashfs-tools:squashfs-tools/reader.c:159`
- Alignment applies only to block 0 of the file, and only if block 0 is actually written (not sparse); later blocks follow contiguously. `squashfs-tools:squashfs-tools/mksquashfs.c:2739` `squashfs-tools:squashfs-tools/virt_disk_pos.h:53`
- `-pf` lines up to 16384 bytes; `\` continues a line, `#` comments, blank lines skipped. Longer symlink targets need continuation lines. `squashfs-tools:squashfs-tools/pseudo.c:1258`
- The same pseudo path twice: the second is ignored with a message and the build succeeds. `squashfs-tools:squashfs-tools/pseudo.c:141`
- `user.*` is silently dropped on anything but regular files and directories. `squashfs-tools:squashfs-tools/xattr.c:644`
- `-xattrs-add` goes on every inode including the root, so trusted./security. adds make every inode extended. `squashfs-tools:squashfs-tools/xattr.c:538`
- A value of 8 or more bytes already stored is referenced out of line, even if it is under the inline limit. `squashfs-tools:squashfs-tools/xattr.c:256` `squashfs-tools:squashfs-tools/xattr.c:395`
- uname/gname that resolve on the build host override the tar's numeric ids; `-numeric-owner` keeps the numbers. `squashfs-tools:squashfs-tools/tar.c:1480` `squashfs-tools:squashfs-tools/mksquashfs.c:6703`
- Directories implied by paths but absent from the tar: mode 0755, builder's uid/gid, unless `-default-mode/-uid/-gid`. `squashfs-tools:squashfs-tools/tar.c:411`
- A repeated path keeps the FIRST entry (tar extraction would keep the last); file-versus-directory conflicts are fatal; `.`/`..` components are fatal. `squashfs-tools:squashfs-tools/tar.c:476` `squashfs-tools:squashfs-tools/tar.c:502` `squashfs-tools:squashfs-tools/tar.c:514`
