# squashfs driver (Linux v7.3), directory part

Source: linux v7.3, `fs/squashfs/`. Line numbers are the file's own. None of these paths sits behind a compile-time switch (`TRACE` is debug output only). `SQUASHFS_DEVBLK_SIZE` (`CONFIG_SQUASHFS_4K_DEVBLK_SIZE`, squashfs_fs.h:22-26) does not change directory outcomes.
Return convention: readdir returns 0 even on corruption (it logs `ERROR` only). A directory that fails mid-read lists the entries emitted so far and ends, with no error to userspace (dir.c:213-216). lookup returns an `ERR_PTR` on errors (namei.c:216-225).
Constants: SQUASHFS_METADATA_SIZE 8192 (squashfs_fs.h:18), SQUASHFS_NAME_LEN 256 (squashfs_fs.h:32, comment "not 255"), SQUASHFS_DIR_COUNT 256 (squashfs_fs.h:36), SQUASHFS_MAX_DIR_TYPE 7 (squashfs_fs.h:95).

## check: directory on-disk structures (read side)
- Header `squashfs_dir_header`, 12 bytes: count(le32), start_block(le32), inode_number(le32) (squashfs_fs.h:418-422). Entry `squashfs_dir_entry`, 8 bytes then name: offset(le16), inode_number(le16, signed delta), type(le16), size(le16, name length - 1) (squashfs_fs.h:410-416). Index `squashfs_dir_index`, 12 bytes then name: index(le32), start_block(le32), size(le32, name length - 1) (squashfs_fs.h:263-268).
- Directory inode (type 1), 32 bytes: inode_number@12, start_block@16, nlink@20, file_size(le16)@24, offset(le16)@26, parent_inode@28 (squashfs_fs.h:366-378). Extended (type 8), 40 bytes: nlink@16, file_size(le32)@20, start_block@24, parent_inode@28, i_count(le16)@32, offset(le16)@34, xattr@36, then index[] (squashfs_fs.h:380-395).
- Metadata reads go through `squashfs_read_metadata` (cache.c:437-481). It returns `-EIO` if offset < 0 or >= 8192 (cache.c:449-450). It returns `-EIO` if offset >= the decompressed block length (cache.c:457-459). It returns the cache entry's own error as is (cache.c:454-456). A read that ends exactly at the end of a block continues at `entry->next_index`, offset 0 (cache.c:468-471), so a header, entry or name can span two metadata blocks.

## check: directory inode read (DIR_TYPE and LDIR_TYPE)
- Entry point: `squashfs_read_inode` (inode.c:107). Location: block = (ino>>16) + inode_table, offset = ino & 0xffff (squashfs_fs.h:130-132, inode.c:111-112). The base is read first (inode.c:122), then `squashfs_new_inode` (inode.c:44).
- `squashfs_new_inode` guards (inode.c:44-76): inode_number == 0 -> `-EINVAL` (inode.c:51-53). A uid or gid index outside the id table -> the error of `squashfs_get_id`. A `mode` carrying any S_IFMT bit -> `-EIO` (inode.c:72-73). The file type comes only from `inode_type`; the mode field must hold permission bits only.
- Unknown `inode_type` -> `-EINVAL` (inode.c:428-430). The inode read fails, so lookup of that name returns the error.
- DIR_TYPE (inode.c:247-271): i_size = file_size (16 bit), nlink from the field, start = start_block, offset = offset field (16 bit), `dir_idx_cnt = 0`, parent = parent_inode. There is no check that offset < 8192 or that start_block lies inside the table here; a bad offset fails later with `-EIO` in `squashfs_read_metadata`. nlink and parent_inode are not validated.
- LDIR_TYPE (inode.c:272-298): i_size = file_size (32 bit), `dir_idx_start/offset` = the position just after the fixed 40 bytes (the index array), `dir_idx_cnt = i_count` (le16), parent as above. The index is NOT read at inode-read time, so a bad index never fails the inode read. xattr: if xattr != 0xffffffff and an xattr table exists, `squashfs_xattr_lookup` runs and its error fails the read (inode.c:433-441); with no xattr table the field is ignored (inode.c:433).
- i_size includes the 3 bytes that the writer adds; the listing length is i_size - 3 (see `check: readdir f_pos arithmetic`).

## check: directory header count
- readdir: `dir_count = le32(count)+1`; `dir_count > SQUASHFS_DIR_COUNT (256)` -> `failed_read`, the listing stops and 0 is returned (dir.c:162-165). The stored count field must be <= 255 (1..256 entries per header).
- lookup: same test, but the result is `-EIO` through `data_error` (namei.c:163-166, 216-217).
- A new header starts when the inode metadata block changes (namei.c:19-27 comment). The reader does not check the count against anything else, nor the header's start_block or inode_number ranges.
- The loop `while (length < i_size)` (dir.c:151, namei.c:152) decides continuation between headers; the listing ends when the running length reaches file_size, not at a terminator.

## check: directory entry name length
- `size = le16(dire->size)+1`; `size > SQUASHFS_NAME_LEN (256)` -> readdir `failed_read` (dir.c:176-180); lookup `-EIO` (namei.c:177-181). The stored size field must be <= 255, a name of 1..256 bytes. The buffers are allocated NAME_LEN+1 (dir.c:110, namei.c:136).
- lookup: `len > SQUASHFS_NAME_LEN` -> `-ENAMETOOLONG` (namei.c:142-145). The VFS limit NAME_MAX 255 applies before this, so a 256-byte name is listed by readdir but unreachable by lookup. `unobserved`: Phase 2 behaviour with a 256-byte name.
- A zero-length name cannot be represented (size field 0 means 1 byte). Names are not checked for '/', NUL, ".", ".."; readdir emits them as stored. The reader NUL-terminates (dir.c:192); `size` is what is passed to `dir_emit`.
- A name read past the directory table end gives `-EIO` from `squashfs_read_metadata` -> `failed_read` / `read_failure`.

## check: directory entry type
- readdir: `type = le16(dire->type)`; `type > SQUASHFS_MAX_DIR_TYPE (7)` -> `failed_read` (dir.c:195-198). Table `squashfs_filetype_table` index 0..7 -> DT_UNKNOWN, DT_DIR, DT_REG, DT_LNK, DT_BLK, DT_CHR, DT_FIFO, DT_SOCK (dir.c:27-29). Type 0 is accepted (DT_UNKNOWN). Entries carry the BASIC inode type 1-7.
- The check runs only for entries at or after the resume position (after the `ctx->pos >= length` skip, dir.c:189-190), so a bad type in an entry before the resume position is never examined.
- lookup never reads the entry's type; the file type of the result comes from the target inode's own `inode_type` (inode.c:134). An entry-type versus inode-type mismatch is not detected.

## check: inode number arithmetic
- readdir: `inode_number = le32(dirh.inode_number) + (short)le16(dire->inode_number)` (dir.c:193-194): the entry value is a signed 16-bit delta added to the header base, in unsigned int (wraps mod 2^32). It is reported as d_ino with no range check.
- lookup: same arithmetic into `ino_num` (namei.c:198-199), passed to `squashfs_iget(sb, SQUASHFS_MKINODE(start_block, offset), ino_num)` (namei.c:196-206). `iget_locked(sb, ino_number)` keys the VFS inode cache by this number (inode.c:82). If that number is already cached, the cached inode is returned without reading the on-disk inode (inode.c:89-90), so a wrong delta that collides with another inode's number returns the other inode. If not cached, the inode is read and `i_ino` is set from the inode's own inode_number field (inode.c:51); a mismatch with the directory's number is not detected.
- The inode location is `dirh.start_block` (le32, relative to inode_table_start) and `dire->offset` (le16): `SQUASHFS_MKINODE(blk, off)` = blk<<16 | off (squashfs_fs.h:134; namei.c:196-200). An offset >= 8192 gives `-EIO` at the inode read (cache.c:449).

## check: dot and dotdot
- Never stored on disk. readdir invents them while `ctx->pos < 3`: pos 0 -> "." (size 1, ino = i_ino, DT_DIR); otherwise ".." (size 2, ino = `squashfs_i(inode)->parent` = the directory inode's parent_inode, DT_DIR); `ctx->pos += size`, so pos goes 0 -> 1 -> 3 (dir.c:124-143).
- A listing that holds literal "." or ".." entries lists them again (no filtering).
- lookup has no special case for "." or ".."; the VFS resolves those before squashfs_lookup.
- parent_inode is not validated; the reader reports what the writer wrote. `unobserved`: the root's parent_inode per writer.

## check: readdir f_pos arithmetic
- External f_pos = internal + 3 (dir.c:51-58, 121-122). Internal f_pos = byte offset into the listing after the entry just returned; `length` adds 12 per header and 8 + size per entry (dir.c:160, 187); `ctx->pos = length` after each emitted entry (dir.c:205).
- Resume: `get_dir_index_using_offset` returns f_pos unchanged for f_pos <= 3 (dir.c:56-57), so `length` starts at 3, and the outer loop is `while (length < i_size)` with i_size = file_size = listing + 3. Entries with `ctx->pos >= length` are skipped (dir.c:189-190). An empty directory has file_size 3: the loop does not run, only `.` and `..` appear.
- A file_size smaller than the real listing: the outer test runs only between headers, so the whole header being read is processed; no further header is read. A file_size larger than the listing reads past the directory data -> `-EIO` -> `failed_read` (entries before it stay emitted).
- The inner `while (dir_count--)` loop has no check against i_size.

## check: directory index use (DIRIDX)
- Only extended directories (type 8) have an index; DIR_TYPE sets `dir_idx_cnt = 0` (inode.c:263), so both index functions run zero iterations and return length + 3 = 3.
- The index is optional: on any read error or malformed entry the code `break`s and uses what was gathered so far (comments dir.c:35-37 and namei.c:59-62; breaks at dir.c:63-64, 76-77, 80-81 and namei.c:83-84, 88-89, 93-94). Nothing in the index fails a lookup or readdir; a wrong index only moves the scan start (an entry can become unreachable).
- lookup (`get_dir_index_using_name`, namei.c:63-117): allocation failure -> returns 3 (namei.c:74-78). For i in 0..i_count: read the 12-byte index (namei.c:81-84); `size = le32(size)+1 > 256` -> break (namei.c:87-89); read name (namei.c:91-94); NUL-terminate (namei.c:96); `strcmp(index->name, name) > 0` -> break (namei.c:98-99), so the LAST index entry with name <= the sought name wins; else `length = le32(index)` and `*next_block = le32(start_block) + directory_table` (namei.c:101-103). Then `*next_offset = (length + *next_offset) % 8192` (namei.c:106) and return `length + 3` (namei.c:116).
- The index field is a byte offset into the listing counted from its first header; start_block is relative to directory_table_start. The reader's offset arithmetic (namei.c:106, dir.c:89) holds only if the listing bytes before that header are laid out contiguously across 8192-byte blocks as the writer wrote them.
- The reader does not check that the index name equals the first entry's name of the header it points to (writer rule). Comparison is `strcmp` on NUL-terminated names (unsigned bytes).
- readdir (`get_dir_index_using_offset`, dir.c:39-95): f_pos <= 3 returned as is (dir.c:56-57); else f_pos -= 3 and scan: `index > f_pos` -> break (dir.c:66-71); `size = le32(size)+1 > 256` -> break (dir.c:73-77); skip the name (dir.c:79-82); `length = index`, next_block set (dir.c:84-86); `*next_offset` (dir.c:89); return length + 3 (dir.c:94).
- i_count (le16) only bounds the loop. The index bytes follow the fixed inode and are read through `squashfs_read_metadata`, so they can span blocks.
- Defaults before the index: `block = start + directory_table`, `offset = offset field` (namei.c:129-130, dir.c:102-103); the index replaces `block` and adds to `offset`.
- `unobserved`: what the writers put in i_count and when they emit an index (writer traces).

## check: sorted lookup
- `squashfs_lookup` (namei.c:120-226). Order: allocate `dire` (`-ENOMEM`, namei.c:136-140); `len > 256` -> `-ENAMETOOLONG` (namei.c:142-145); index (above); linear scan.
- Per entry, after the name is read: `if (name[0] < dire->name[0]) goto exit_lookup` (namei.c:190-191). The search stops with "not found" (`d_splice_alias(NULL)`, a negative dentry) as soon as an entry's first byte is greater than the sought name's first byte; within equal first bytes the scan is linear. `name` is `const unsigned char *` and `dire->name` is `char` (signed on x86), so bytes >= 0x80 compare differently by architecture. `unobserved`: Phase 2 host assumed x86.
- A match needs `len == size && !strncmp(name, dire->name, len)` (namei.c:193). Then `squashfs_iget`; its error is not returned directly: the ERR_PTR goes to `d_splice_alias` (namei.c:206-207, 214), which returns it, so lookup fails with the iget error (`-EINVAL`, `-EIO`).
- Unsorted listing: an entry whose first byte sorts after the sought name's ends the search early, so an existing name is reported not found while readdir still lists it. Duplicate names: the first match wins.
- Errors: read failure of header, entry or name -> `read_failure` -> ERR_PTR(err), usually `-EIO`; dir_count > 256 or name size > 256 -> `-EIO` (namei.c:216-225). A scan that reaches `length >= i_size` with no match gives a negative dentry, no error.

## check: readdir failure outcomes
- Any `squashfs_read_metadata` error, dir_count > 256, name size > 256, or type > 7 in readdir: `ERROR("Unable to read directory block")` and return 0 (dir.c:213-216). Userspace sees a short listing, not an error. `dir_emit` returning false (buffer full) -> `finish`, resumes later at `ctx->pos` (dir.c:200-203).
- Allocation failure: finish, 0 (dir.c:110-114).
- Mount reads only the root INODE (super.c:453), never its listing: a bad root listing does not fail the mount.

## check: fragment link in inode.c (for FRAG stubs)
- REG_TYPE: `frag != 0xffffffff` and `(file_size & (block_size-1)) == 0` -> `-EINVAL` (inode.c:149-157). Then `squashfs_frag_lookup(sb, frag, &frag_blk)`; a negative result is returned as the error (inode.c:158-163). Fragment index 0xffffffff: no fragment, offset ignored (inode.c:164-168). LREG_TYPE: negative i_size -> `-EINVAL` (inode.c:200-203); the same fragment checks follow (inode.c:204-218).
- Such a failure fails that file's inode read (lookup of that name), not the directory.
- fragment.c, block.c, decompressor.c (COMP, META, FRAG packing detail) are not traced in this unit: `unobserved` here.

# squashfs driver (reference-reader), packing part: compression, metadata blocks, fragments

Source: linux v7.3 `fs/squashfs/` (abbreviated `L:`). Line numbers are v7.3. Entry for every mount check: `squashfs_fill_super` (L:super.c:180). Not traced here: dir/namei/xattr/export code. Kernel flags other than COMP_OPT are never consulted by the packing code (see `## check: superblock flags are informational`).

## check: mount path to the first block read
- `squashfs_fill_super` L:super.c:180 calls `sb_min_blocksize(sb, SQUASHFS_DEVBLK_SIZE)` (super.c:190). DEVBLK_SIZE is 1024, or 4096 with `CONFIG_SQUASHFS_4K_DEVBLK_SIZE` (squashfs_fs.h:23-26). Result 0 gives `-EINVAL` "unable to set blocksize" (super.c:194).
- `bytes_used` is first set to the dummy `sizeof(*sblk)` (96), then the superblock is read with `squashfs_read_table(sb, 0, 96)` (super.c:220-221). Read failure gives "unable to read squashfs_super_block" and `failed_mount`.
- `s_magic != SQUASHFS_MAGIC` gives -EINVAL; the message is printed only without `SB_SILENT` (super.c:233-239).
- Order of checks after magic: major/minor + compression id (248), `bytes_used` (258), `block_size` (264), PAGE_SIZE (272), `block_log` (279), block_size == 1<<block_log (284), root inode offset (289), caches (322-336), decompressor setup incl. options block (353), xattr id table (362), id table (382), lookup table (393), fragment table (410-431), directory/inode table order (433-444), root inode read (453).
- Failure exits: `insanity:` prints "squashfs image failed sanity check" and falls into `failed_mount:` (super.c:472-488). The returned errno is whatever `err` held at the `goto`. Most `goto insanity` leave `err = -EINVAL` (set at 230). The decompressor-setup failure sets `err = PTR_ERR(stream)` first (354-357), so a bad options block returns its own errno (-EIO or -EINVAL) with the "sanity check" message.

## check: compression id lookup and supported decompressors
- `supported_squashfs_filesystem` L:super.c:152: major < 4 gives "older Squashfs ... unsupported", NULL; major > 4 or minor > 0 gives "trying to mount newer", NULL (158-167). Then `squashfs_lookup_decompressor(id)` (169).
- Table `decompressor[]` L:decompressor.c:64-72 in order zlib(1), lz4(5), lzo(3), xz(4), lzma(2), zstd(6), unknown(id 0). The lookup (75-84) scans until `decompressor[i]->id == 0`; an id matching no entry ends on `squashfs_unknown_comp_ops` (name "unknown", supported 0). So ids 0 and 7 and above are refused: `!decompressor->supported` gives errorf `Filesystem uses "unknown" compression. This is not supported` (super.c:170-173), NULL, `failed_mount`, `err = -EINVAL`.
- LZMA (id 2): `squashfs_lzma_unsupported_comp_ops` (decompressor.c:26-28), `supported` 0. v7.3 has no `CONFIG_SQUASHFS_LZMA` (Kconfig lists only ZLIB, LZ4, LZO, XZ, ZSTD, Kconfig:-213--143). So an lzma image (id 2) is always refused with `Filesystem uses "lzma" compression. This is not supported`, mount -EINVAL, whatever the build. an unknown case's "kernel supports it only when built with LZMA" does not hold for v7.3; SQUASHFS-COMP-006 is right.
- Compiled out: for each of LZ4/LZO/XZ/ZLIB/ZSTD without its Kconfig symbol a stub with NULL ops and `supported` 0 is used (decompressor.c:30-58). Same refusal text with that name ("lz4", "lzo", "xz", "zlib", "zstd"). With the symbol, the wrapper's `squashfs_<x>_comp_ops` (`.supported = 1`) is used: zlib (zlib_wrapper.c:128-135), xz (xz_wrapper.c:187-196), lz4, lzo, zstd (zstd_wrapper.c:146-). Kconfig: ZLIB `default y`, the others default n, each `select`s its kernel library (Kconfig:173-243).
- The compression id is the le16 at superblock offset 20 (`sblk->compression`, super.c:252). Ids: ZLIB 1, LZMA 2, LZO 3, XZ 4, LZ4 5, ZSTD 6 (squashfs_fs.h:234-239).

## check: compressor options block (COMP_OPT flag, bit 10)
- Path: `squashfs_decompressor_setup` (decompressor.c:128), `get_comp_opts` (87), `squashfs_comp_opts` (decompressor.h:27), wrapper `comp_opts` callback; then `thread_ops->create`, wrapper `init(msblk, comp_opts)` (decompressor_single.c:37; decompressor_multi.c:87,155).
- Flag bit: `SQUASHFS_COMP_OPT` = 10, `SQUASHFS_COMP_OPTS(flags)` (squashfs_fs.h:50,75). Only bit 10 of the flags is read by the driver.
- Flag set: kmalloc(PAGE_SIZE), page actor of 1 page (decompressor.c:98-104), then `squashfs_read_data(sb, 96, length=0, NULL, actor)` (110). That is a **metadata block read at byte 96**, right after the superblock: 2-byte header, bit 15 set = stored, clear = compressed; `length` = header low 15 bits (0 gives 32768). The returned decompressed byte count is the `len` given to the callback. A read error gives `comp_opts = ERR_PTR(length)` and the mount fails.
  - The output is one page: a stored options block longer than the actor (PAGE_SIZE) fails `length > output->length` with -EIO (block.c:351). The block must also satisfy `index + length <= bytes_used` (351-352) and `index + 2 <= bytes_used` (315).
- Flag clear: `buffer = NULL`, `length = 0`; the callback is called with `(NULL, 0)` (decompressor.c:119).
- Per decompressor:
  - **zlib, lzo, zstd**: no `comp_opts` in the ops table (zlib_wrapper.c:128-135; lzo and zstd likewise), so `squashfs_comp_opts` returns NULL (decompressor.h:30-31). A set COMP_OPT flag makes the block be read (it must be readable, or the mount fails) but its **content is ignored**. Relevant to SQUASHFS-COMP-009, SQUASHFS-COMP-017 and SQUASHFS-COMP-018.
  - **xz** `squashfs_xz_comp_opts` (xz_wrapper.c:38-78). With a buffer (flag set): `len < 8` gives -EIO (53-56). `dict_size` = le32 at offset 0 (58); `n = ffs(dict_size)-1`; accepted only if `dict_size > 0` and (`dict_size == 1<<n` or `== (1<<n)+(1<<(n+1))`), else -EIO (61-66). Bytes beyond 8 are ignored (OpenWrt long form is fine, SQUASHFS-COMP-016). The `flags` field (offset 4, BCJ bits) is **not read**; the kernel xz decoder takes filters from the xz stream. No bound on dict_size except the shape (8192 and 1048576 pass); dict_size is an `int`, so a value >= 2^31 is negative and gives -EIO. Flag clear (NULL buffer): `dict_size = max(block_size, SQUASHFS_METADATA_SIZE = 8192)` (69-70). `xz_dec_init(XZ_PREALLOC, dict_size)` returning NULL gives -ENOMEM (93-98). A stream needing a bigger dictionary than dict_size fails at decode: `xz_err != XZ_OK` gives -EIO (175-178).
  - **lz4** `lz4_comp_opts` (lz4_wrapper.c, function at about line 32-48 of that file): `comp_opts == NULL || len < 8` gives -EIO, so **an lz4 image with the COMP_OPT flag clear is refused at mount** (comment: "LZ4 compressed filesystems always have compression options"). `version != 1` (LZ4_LEGACY) gives ERROR "Unknown LZ4 version" and -EINVAL. The `flags` field (offset 4, HC bit) is not read. Returns NULL.
- Error propagation: `IS_ERR(comp_opts)` returns up (decompressor.c:133); `fill_super` then sets `err = PTR_ERR`, `msblk->stream = NULL`, `goto insanity` (super.c:353-357).
- Compressed options block (header bit 15 clear): `squashfs_read_data` takes the compressed branch (block.c:364-369), but `msblk->stream` is still NULL during setup (assigned only after `squashfs_decompressor_setup` returns, super.c:353), so `if (!msblk->stream) res = -EIO` (block.c:365-367). A compressed options block therefore always fails the mount with -EIO. This contradicts an earlier stub ("kernel decompresses it"). Read from the code only; confirm in Phase 2.

## check: block size and block log
- `block_size` = le32 at offset 12. `> SQUASHFS_FILE_MAX_SIZE (1048576)` goes to `insanity` (super.c:264-266; squashfs_fs.h:29).
- `PAGE_SIZE > block_size`: errorf "Page size > filesystem block size (%d). This is currently not supported!", `failed_mount`, err -EINVAL (super.c:272-276). With 4 KiB pages, 4096 is the minimum accepted (SQUASHFS-COMP-022, SQUASHFS-FRAG-016). On 16K or 64K page hosts, 4096 and 8192 images fail.
- `block_log` = le16 at offset 22; `> 20` goes to `failed_mount` (-EINVAL) (279-281). `block_size != 1 << block_log` goes to `insanity` (284-285). There is no other lower bound or power-of-two test, and no check of 0 (0 fails the PAGE_SIZE rule).
- block_size is used for: xz default dict (above); lz4/lzo/zstd buffer sizes `max(block_size, 8192)`; data cache entries of `block_size` (super.c:330-331); fragment cache entries of `block_size` (415-416).

## check: data block size word (bit 24, 24-bit size)
- Block list words are le32 (`read_indexes` file.c:162-197; `read_blocklist` around file.c:330-363). `squashfs_block_size(raw)`: `raw >> 25 != 0` gives -EIO, else raw (squashfs_fs.h:120-124). Bit 24 is `SQUASHFS_COMPRESSED_BIT_BLOCK` (113); `SQUASHFS_COMPRESSED_BLOCK(B) = !(B & bit24)`; size = `B & ~bit24` (115-118).
- `squashfs_read_data(sb, index, length != 0, ...)` data branch (block.c:299-306): compressed = bit 24 clear, length = low 24 bits.
- **A size word of 0 is a hole**: `read_blocklist` returns 0 and `squashfs_read_folio` calls `squashfs_readpage_sparse`, a zero fill (file.c:486-489; readahead file.c:623-627). Nothing is read from disk. A word with only bit 24 set (0x01000000) is NOT a hole: the word is non-zero, and squashfs_read_data refuses length 0 with -EIO (block.c:299-306,351).
- Checks (block.c:351-355): `length <= 0 || length > output->length || index + length > bytes_used` gives -EIO, ERROR "Failed to read block 0x%llx: %d"; with the `errors=panic` mount option it panics (381-382). `output->length` for a file data block is block_size. A stored size equal to block_size is accepted (SQUASHFS-COMP-021); more than block_size gives -EIO.
- Under `CONFIG_SQUASHFS_FILE_DIRECT`, `res != expected` gives -EIO (file_direct.c:83-85). The `CONFIG_SQUASHFS_FILE_CACHE` build copies what was decompressed via `squashfs_copy_cache` (file.c:392-433).
- Bit 24 set: `copy_bio_to_actor(bio, output, offset, length)` (block.c:370-372), no decompression, no check of the superblock NOD flag. Bit 24 clear: needs `msblk->stream` (365), then `thread_ops->decompress` to the wrapper; wrapper failures become -EIO (zlib_wrapper.c:79,103,113,123; xz_wrapper.c:148,177; lz4 `res < 0`; lzo failed label; zstd).
- Stream formats seen by the decoders: zlib `zlib_inflateInit` then `zlib_inflate(Z_SYNC_FLUSH)` until `Z_STREAM_END` (zlib_wrapper.c:101-113), so a zlib header is required, level and deflate strategy do not matter. lz4 `LZ4_decompress_safe` on a raw block, not a frame (SQUASHFS-COMP-023). lzo `lzo1x_decompress_safe`; every LZO1X variant decodes alike. xz `xz_dec_run` must reach `XZ_STREAM_END`. zstd `zstd_decompress_stream` until it returns 0.

## check: metadata block header
- A metadata read is `squashfs_read_data` with `length == 0` (block.c:307-350). It reads the 2 bytes at `index`, little-endian, including when the second byte lies in the next page/device block (330-339; covers SQUASHFS-META-010).
- `index + 2 > bytes_used` gives -EIO (315).
- `SQUASHFS_COMPRESSED_BIT` = 1<<15 (squashfs_fs.h:106); `SQUASHFS_COMPRESSED(B) = !(B & bit15)`; `SQUASHFS_COMPRESSED_SIZE(B) = (B & ~bit15) ? B & ~bit15 : bit15` (108-111): **low 15 bits zero means size 32768**.
- Then `length > output->length` gives -EIO. Metadata cache entries have `output->length` = `SQUASHFS_METADATA_SIZE` = 8192 (`squashfs_cache_init("metadata", SQUASHFS_CACHED_BLKS, 8192)`, super.c:322-323). Accepted stored length is 1..8192; header 0x8000 (size 0) becomes 32768 and fails; 8193..32767 also fail. Uncompressed 8192 = header 0xA000 is accepted (SQUASHFS-META-003); one byte = 0x8001 is accepted (SQUASHFS-META-004).
- For a compressed block the header holds the compressed length (1..8192 passes the length test); the decompressed result must fit the 8192-byte output, otherwise the wrapper fails with -EIO.
- `*next_index = index + length` is set after `index += 2` (block.c:346,357-358), i.e. the end of this block. `squashfs_read_metadata` (cache.c:437-481) moves to `next_index` when `*offset == entry->length`. So when one structure spans two metadata blocks, they must be contiguous (SQUASHFS-META-009, SQUASHFS-META-014). Where each block start comes from a table or inode, gaps are fine (SQUASHFS-META-019).
- `squashfs_read_metadata(sb, buffer, &block, &offset, length)`: `length < 0` gives -EIO; `*offset < 0 || *offset >= 8192` gives -EIO (so offset 8191 is the largest, SQUASHFS-META-015); per block: `entry->error` is returned; `*offset >= entry->length` gives -EIO. A decompressed block shorter than 8192 is legal.
- Metadata cache: `SQUASHFS_CACHED_BLKS` = 8 entries, round-robin eviction, refcounted (squashfs_fs.h:205; cache.c:112-230). No on-disk effect (SQUASHFS-META-020).

## check: superblock flags are informational
- `flags` = le16 at offset 24 (super.c:297) is used only in TRACE lines (300-303) and passed to `squashfs_decompressor_setup`, where only bit 10 is tested (decompressor.c:97). UNCOMPRESSED_INODES/DATA/FRAGMENTS/IDS/XATTRS, NO_FRAG, ALWAYS_FRAG, DUPLICATE are not branched on in the files traced (super.c, block.c, cache.c, fragment.c, decompressor*.c, file*.c, inode.c). The kernel decodes each block by its own bit 15 / bit 24, reads the fragment table whenever `fragments != 0`, and reads the lookup table whenever `lookup_table_start != SQUASHFS_INVALID_BLK`. xattr*.c, id.c and export.c do not read the flags either (read whole, option check 2026-12).

## check: fragment table (superblock, index table, entries)
- `fragments` = le32 at offset 16 (super.c:295). If `fragments == 0`, `goto check_directory_table` (412-413): `fragment_table_start` is not read and not validated (SQUASHFS-FRAG-001, SQUASHFS-FRAG-002: -1, 0 or any value passes) and `next_table` stays the previous table start (lookup table, else id table first block). The NO_FRAG and ALWAYS_FRAG flags are irrelevant.
- `fragments != 0` (415-431): `squashfs_cache_init("fragment", min(SQUASHFS_CACHED_FRAGMENTS, fragments), block_size)`. `SQUASHFS_CACHED_FRAGMENTS = CONFIG_SQUASHFS_FRAGMENT_CACHE_SIZE`, default 3, changeable only with `CONFIG_SQUASHFS_EMBEDDED` (Kconfig:275-). Allocation failure gives -ENOMEM.
- `squashfs_read_fragment_index_table(sb, fragment_table_start, next_table, fragments)` (fragment.c:63-89): `length = SQUASHFS_FRAGMENT_INDEX_BYTES(fragments)` = `ceil(fragments*16 / 8192) * 8` (squashfs_fs.h:138-151). So 512 entries need 1 pointer, 513 need 2, 1024 need 2, 1025 need 3 (SQUASHFS-FRAG-006, SQUASHFS-FRAG-007, SQUASHFS-FRAG-008, SQUASHFS-FRAG-020, SQUASHFS-FRAG-021). Checks: `fragment_table_start + length > next_table` gives -EINVAL (74-75), message "unable to read fragment index table". Then `squashfs_read_table` (cache.c:515-557) reads the index as an uncompressed table (`length | SQUASHFS_COMPRESSED_BIT_BLOCK`), failing -EIO when `start + length > bytes_used` (block.c:351). Finally `le64(table[0]) >= fragment_table_start` gives -EINVAL (83-86).
- `next_table = table[0]` (super.c:431). Then `directory_table > next_table` goes to insanity (435-438) and `inode_table >= directory_table` goes to insanity (441-444), both -EINVAL. So the layout inode table < directory table <= first fragment metadata block, fragment index after its metadata, and before the previously read tables, is enforced (SQUASHFS-FRAG-029).
- Only `table[0]` is checked at mount; `table[i]` are used unchecked at lookup time (fragment.c:48).
- Lookup `squashfs_frag_lookup` (fragment.c:35-57): `fragment >= msblk->fragments` gives -EIO (43-44). `block = fragment*16/8192`, `offset = fragment*16 % 8192`; `start_block = le64(fragment_index[block])`; `squashfs_read_metadata` reads 16 bytes through the metadata cache (so the metadata header rules apply to fragment table blocks, compressed or stored; `unused` is read and ignored, SQUASHFS-FRAG-009). Returns `*fragment_block = le64(entry.start_block)` and `squashfs_block_size(entry.size)`: `size >> 25 != 0` gives -EIO, else the word including bit 24 (SQUASHFS-FRAG-004, SQUASHFS-FRAG-005, SQUASHFS-FRAG-022). Entry: start_block le64, size le32, unused le32 (squashfs_fs.h:424).
- Lookup runs only when an inode is read (inode.c:148-160, 204-212), so a bad entry fails that inode, not the mount.
- `SQUASHFS_INVALID_BLK` is not compared for the fragment table (only xattr and lookup tables are, super.c:363, 394).

## check: inode fragment fields (reg and lreg)
- `squashfs_read_inode` regular file (inode.c:140-176): `frag = le32 fragment`. If `frag != SQUASHFS_INVALID_FRAG (0xffffffff)`: `(file_size & (block_size-1)) == 0` gives -EINVAL, the inode is refused (149-155); else `frag_offset = le32 offset` and `frag_size = squashfs_frag_lookup(...)`, a negative result fails the inode (156-160). If `frag == INVALID_FRAG`: `fragment_block = SQUASHFS_INVALID_BLK`, size 0, offset 0 (162-166). Stored in `squashfs_i(inode)` (174-176). The lreg path (inode.c:200-236) has the same checks.
- Nothing checks `frag_offset + tail_size <= block size` at inode read. At read time `squashfs_get_fragment(sb, fragment_block, fragment_size)` calls `squashfs_cache_get(fragment_cache, start_block, length = entry size word)`. If the entry size word is 0, `length` is 0 and `squashfs_read_data` takes the metadata branch at that start_block (block.c:299-307; writers never produce it).
- Tail read, `CONFIG_SQUASHFS_FILE_CACHE`: `squashfs_read_folio` (file.c:462-503): `index < file_end || fragment_block == INVALID_BLK` takes the block list path; else (last block of a file with a fragment) `squashfs_readpage_fragment` (436-453), then `squashfs_copy_cache(folio, buffer, expected, fragment_offset)` (392-433). Sparse blocks: `squashfs_readpage_sparse` (456). `squashfs_readahead` (574-) does the same, fragment case at 614-620 (`squashfs_readahead_fragment`, 505-).
- A small file in a fragment has an empty block list, `file_end == 0`, `fragment_block != INVALID_BLK`, so the fragment path is taken. Tail length = `i_size & (block_size-1)` (file.c:468-470).

## check: Kconfig choices that change packing-area outcomes
- `SQUASHFS_FILE_CACHE` vs `SQUASHFS_FILE_DIRECT` (Kconfig:41-55; squashfs.h:17-20): CACHE sets `SQUASHFS_READ_PAGES = msblk->max_thread_num` entries in the `read_page` cache (super.c:330-331) and uses `file_cache.c`. DIRECT sets `SQUASHFS_READ_PAGES = 0` (no read_page cache) and uses `file_direct.c`, which demands `res == expected` after the read (file_direct.c:83-85), so a data block that decompresses to a different size fails with -EIO under DIRECT (CACHE behaviour for this: hypothesis).
- `SQUASHFS_DECOMP_SINGLE/MULTI/MULTI_PERCPU`, `CHOICE_DECOMP_BY_MOUNT`, `MOUNT_DECOMP_THREADS` (Kconfig:57-140; super.c:72-125): only the `threads=` mount option (`single|multi|percpu|N`; otherwise -EINVAL) and parallelism. No effect on accepted image content.
- `SQUASHFS_4K_DEVBLK_SIZE`: device block 4096 (equal to PAGE_SIZE on 4K hosts) creates `cache_mapping` (super.c:338-351) and uses `squashfs_bio_read_cached` (block.c:261-264). No change in which images are accepted. `SQUASHFS_COMP_CACHE_FULL` (Kconfig:152): extra page caching only (block.c:90-192).
- `SQUASHFS_XATTR`, `SQUASHFS_EMBEDDED`, `SQUASHFS_FRAGMENT_CACHE_SIZE` (Kconfig:142, 270-): fragment cache entry count only (default 3).
- Decompressors: see `## check: compression id lookup and supported decompressors`.

## check: bytes_used and table bounds used by block reads
- `bytes_used` = le64 at offset 40; `bytes_used > bdev_nr_bytes` goes to `failed_mount` (-EINVAL) (super.c:258-261). Every `squashfs_read_data` refuses `index + length > bytes_used` (block.c:351-352). So all tables and blocks must lie within `bytes_used`; bytes after it are never read.

## per-compressor summary (SQUASHFS-COMP-001 to SQUASHFS-COMP-005)
- zlib(1): `CONFIG_SQUASHFS_ZLIB`, no options callback, zlib stream. lzo(3): `CONFIG_SQUASHFS_LZO`, no options callback. xz(4): `CONFIG_SQUASHFS_XZ`, options callback reads dict size. lz4(5): `CONFIG_SQUASHFS_LZ4`, options block required, version 1. zstd(6): `CONFIG_SQUASHFS_ZSTD`, no options callback. lzma(2): never supported in v7.3.

## writer-side options (mksquashfs, gensquashfs, tar2sqfs)
Not traced in this unit (reader only). See the writers' traces for `-noI`, `-noD`, `-noF`, `-noX`, `-no-fragments`, `-always-use-fragments`, `-comp`, `-Xdict-size`, `-Xbcj`, `-Xstrategy`, `-Xhc`.


## check: superblock magic, version and compressor (squashfs_fill_super entry)
Reader entry: `get_tree_bdev` -> `squashfs_fill_super` (linux:fs/squashfs/super.c:180 squashfs_fill_super, :491 squashfs_get_tree). Source: linux v7.3.
- Device block size is set with `sb_min_blocksize(sb, SQUASHFS_DEVBLK_SIZE)` (super.c:190); 0 -> `-EINVAL` "unable to set blocksize" (:194). SQUASHFS_DEVBLK_SIZE is 4096 with CONFIG_SQUASHFS_4K_DEVBLK_SIZE, else 1024 (squashfs_fs.h:22-27).
- The 96-byte superblock is read at SQUASHFS_START (0) by `squashfs_read_table`, with `bytes_used` preset to 96 (super.c:220-221). A read error returns that error after "unable to read squashfs_super_block" (:223-228). An image shorter than 96 bytes fails here.
- Magic: `le32 s_magic != SQUASHFS_MAGIC (0x73717368)` -> `-EINVAL`; the message "Can't find a SQUASHFS superblock" appears only without `SB_SILENT` (super.c:233-239). The byte-swapped magic 0x68737173 is just another wrong value: this kernel has no big-endian path.
- Version: `supported_squashfs_filesystem` (super.c:152-177): major < 4 -> NULL "older Squashfs ... unsupported"; major > 4 or minor > 0 -> NULL "trying to mount newer". Only 4.0 is accepted. NULL -> `goto failed_mount`, err stays -EINVAL (:253-254).
- Compression id: `squashfs_lookup_decompressor(id)`; not supported -> NULL "Filesystem uses ... compression. This is not supported" (:169-174), -EINVAL. The compressor table is in the existing compressor sections.
- Order of checks: magic -> version+compressor -> bytes_used -> block_size > 1 MiB -> PAGE_SIZE > block_size -> block_log > 20 -> block_size != 1<<block_log -> root inode offset. All fail with -EINVAL (err preset at :230); the first failing one decides the message.
- On-disk fields (squashfs_fs.h:241-261 `struct squashfs_super_block`, 96 bytes, no tail): s_magic 0 (u32), inodes 4, mkfs_time 8, block_size 12, fragments 16, compression 20 (u16), block_log 22, flags 24, no_ids 26, s_major 28, s_minor 30, root_inode 32 (u64), bytes_used 40, id_table_start 48, xattr_id_table_start 56, inode_table_start 64, directory_table_start 72, fragment_table_start 80, lookup_table_start 88.

## check: superblock mkfs_time and inode count
- `mkfs_time` (offset 8) is never read by the kernel: the fields super.c uses are magic, major, minor, compression, bytes_used, block_size, block_log, root_inode, inode_table_start, directory_table_start, inodes, fragments, no_ids, flags and the table starts (:233-297, :362-424). Any u32 (0, 0xffffffff) mounts; inode mtimes are independent.
- `inodes` is stored in `msblk->inodes` (super.c:294). It is used only (a) for the export table: `inodes == 0` -> -EINVAL and the exact length check (export.c `squashfs_read_inode_lookup_table`), (b) in `squashfs_inode_lookup`: `ino_num == 0 || ino_num-1 >= inodes` -> -EINVAL (export.c). Without a lookup table `inodes` is never checked: 0, 1 and 0xffffffff all mount. Inode numbers in inodes are not compared with it (inode.c:51-53 refuses only number 0).

## check: root inode reference
- `root_inode` (u64 at 32) = `block<<16 | offset`. The only mount-time check: `SQUASHFS_INODE_OFFSET(root_inode) > SQUASHFS_METADATA_SIZE` (8192) -> `insanity` "squashfs image failed sanity check", -EINVAL (super.c:287-290). Offset exactly 8192 passes (the test is `>`); 8193..65535 fails. The block part (bits 16+) is not checked here.
- Read at the end of mount: `squashfs_read_inode(root, root_inode)` (super.c:453): block = `SQUASHFS_INODE_BLK(ino) + inode_table` (inode.c:111), offset = ino & 0xffff. Any failure (bad block, unknown type, inode_number 0, uid/gid index >= no_ids, mode with S_IFMT bits) -> `make_bad_inode`, error returned, mount fails (super.c:454-458). Offset 8192 passes super.c:289 but `squashfs_read_metadata` refuses an offset >= 8192 on entry (cache.c:449-450): the mount fails with -EIO; it does NOT move to the next block.
- The root's type is not checked in super.c (`d_make_root`); a non-directory root mounts and fails on use.

## check: table order and next_table chain (super.c table checks)
Table reads at mount (super.c:360-444), each gets `next_table` = where it must end:
1. xattr: `xattr_id_table_start == -1LL` (SQUASHFS_INVALID_BLK, squashfs_fs.h:40) -> `next_table = bytes_used`, skip (:362-366). Else `squashfs_read_xattr_id_table` (:369); `next_table` = the xattr_table_start read from its header (:378).
2. id table: `squashfs_read_id_index_table(sb, id_table_start, next_table, no_ids)` (:382); then `next_table = id_table[0]` (:390).
3. export: only if `lookup_table_start != -1LL` (:393-395); reads with next_table = first id block; then `next_table = inode_lookup_table[0]` and `s_export_op` set (:406-408).
4. fragments: only if `fragments != 0` (:411-413); next_table = lookup table's first block (or id's); afterwards `next_table = fragment_index[0]` (:431).
5. `directory_table_start > next_table` -> -EINVAL, insanity (:435-438); `inode_table_start >= directory_table_start` -> -EINVAL (:441-444).
Required on-disk order: inode < directory <= fragment data/ table < export < id < xattr values < xattr id table <= bytes_used, with each index array ending exactly at the next structure's first block (equality checked for id, export; xattr id end = bytes_used).
- Sentinel: only the 64-bit value -1 means absent. The 48-bit value 0xffffffffffff (writers' SQUASHFS_INVALID) is not recognised: it is treated as an offset and the table read or length check fails, refusing the mount. fragment_table_start is not looked at when `fragments == 0`; with `fragments > 0` and -1 the read fails.
- Flags EXPORT (bit 7), NOX/NO_XATTR (8, 9), NOID (11), NO_FRAG, DUPLICATE are not used to decide whether a table exists; presence depends only on the start field (xattr, export) or the counts (fragments, no_ids). Contradictory flags (EXPORT set with lookup_table_start -1, or clear with a valid table) mount; the table is used iff its start field is valid. Flags reach `squashfs_decompressor_setup(sb, flags)` (super.c:353) only; see `## check: superblock flags are informational`.
- bytes_used is covered by `## check: bytes_used and table bounds used by block reads`.

## check: id table lookup
Reader: `squashfs_read_id_index_table` (linux:fs/squashfs/id.c, at mount) and `squashfs_get_id` (id.c, per inode).
- `no_ids` (u16 at 26) == 0 -> -EINVAL ("there should always be at least one id"). Max stored value 65535 (the writers' 65536 does not fit the field).
- `length = SQUASHFS_ID_BLOCK_BYTES(no_ids)` = ceil(no_ids*4/8192)*8 (squashfs_fs.h:171-184). It must equal `next_table - id_table_start`, else -EINVAL: the index array of u64 words ends exactly at the xattr table start (or bytes_used when there is no xattr table).
- Index word checks: `table[n] < table[n+1]` and the step <= 8194 (SQUASHFS_METADATA_SIZE + SQUASHFS_BLOCK_OFFSET); last word `< id_table_start` and within 8194 of it. Any violation -> -EINVAL -> "unable to read id index table", mount fails (super.c:384-389). 2048 ids = 1 word, 2049 = 2, 65535 = 32.
- The index array is read by `squashfs_read_table` with `length | SQUASHFS_COMPRESSED_BIT_BLOCK` (cache.c:541-542): raw bytes, no metadata header.
- Entries are read through `squashfs_read_metadata`; each metadata block's own 2-byte header says compressed or stored (bit 15 set = stored, squashfs_fs.h:106-111). The NOID flag (bit 11) is not consulted. Entry = le32.
- Lookup: `index >= msblk->ids` -> -EINVAL (id.c squashfs_get_id); block = index*4/8192, offset = index*4%8192. A bad uid/guid index fails the inode read (inode.c:55-61); for the root that fails the mount.
- Id values are not validated: 0, 65536, 0xffffffff go to `i_uid_write`/`i_gid_write` (inode.c:63-64). Inodes hold u16 indexes (inode.c:55, 59), so ids >= 65536 exist only in the table.
- uid and gid share one table; a number used as both may be one entry or two; the kernel does not care.

## check: export table (lookup table) read
Reader: `squashfs_read_inode_lookup_table` (linux:fs/squashfs/export.c), only if `lookup_table_start != -1` (super.c:393-405).
- `inodes == 0` -> -EINVAL. `length = SQUASHFS_LOOKUP_BLOCK_BYTES(inodes)` = ceil(inodes*8/8192)*8 must equal `next_table - lookup_table_start`, where next_table = `id_table[0]`, the first id metadata block (super.c:390). Image order: lookup metadata blocks, lookup index, id metadata blocks, id index.
- Index word checks as for the id table (increasing, steps <= 8194, last < lookup_table_start within 8194). 1024 inodes = 1 word, 1025 = 2 words.
- Failure -> "unable to read inode lookup table", mount fails (super.c:400-405). Success installs `squashfs_export_ops` (:408).
- Use only by NFS-style handles: `squashfs_inode_lookup` (export.c): `ino_num == 0 || ino_num-1 >= inodes` -> -EINVAL; entry = le64 `block<<16|offset` at byte (ino_num-1)*8 of the metadata stream, passed to `squashfs_iget` (export.c squashfs_export_iget). A zero entry (unused number) is a valid reference to the inode table start; no check. Normal path lookups and readdir never read this table.
- Per-block header decides compressed or stored; the flags are not consulted.

## check: xattr id table read
Reader: `squashfs_read_xattr_id_table` (linux:fs/squashfs/xattr_id.c:58-132), only when `xattr_id_table_start != -1` (super.c:362-377).
- At `xattr_id_table_start`: 16-byte header `{le64 xattr_table_start; le32 xattr_ids; le32 unused}` (squashfs_fs.h:447-451), then the index array of u64 words up to bytes_used.
- `xattr_ids == 0` -> -EINVAL (xattr_id.c:79). `len = ceil(xattr_ids*16/8192)*8` must equal `bytes_used - (table_start + 16)` (xattr_id.c:82-93): the xattr id table is last in the image.
- Index checks as for id (xattr_id.c:108-124) plus `xattr_table_start < table[0]` (:126). Order: xattr value blocks (from xattr_table_start) < xattr id metadata blocks < header < index.
- Failure -> "unable to read xattr id index table"; any error except `-ENOTSUPP` fails the mount (super.c:371-377). On -ENOTSUPP the mount goes on with `next_table = msblk->xattr_table` (-ENOTSUPP arises only with CONFIG_SQUASHFS_XATTR off, where the stub has stored the header's xattr_table_start there; see that section).
- Per inode: `xattr != 0xffffffff && xattr_id_table != NULL` -> `squashfs_xattr_lookup` (xattr_id.c:28-52): `index >= xattr_ids` -> -EINVAL (fails the inode read); entry `{le64 ref; le32 count; le32 size}`, 16 bytes; `i_blocks += ((size-1)>>9)+1` (inode.c:440). If the xattr table is absent the inode's xattr index is ignored (inode.c:433-443).

## check: xattr entry read and prefix handling
Reader: `squashfs_listxattr` and `squashfs_xattr_get` (linux:fs/squashfs/xattr.c:26, 105). Entry `{le16 type; le16 size; name[size]}` then `{le32 vsize; value[vsize]}` (squashfs_fs.h:430-439).
- List location: ref = `block<<16|offset` relative to `xattr_table_start` (xattr.c:32-34; squashfs_fs.h:200-202); `count` entries are read.
- `squashfs_xattr_handler(type)` (xattr.c:246-263): any bit outside 0x1ff (PREFIX_MASK 0xff | VALUE_OOL 0x100) -> NULL (entry skipped); prefix 0 user., 1 trusted., 2 security.; any other prefix (3 = system ACL, 255) -> NULL. Skipped entries still consume name and value bytes (xattr.c:78-96), so a `system.` entry is never listed nor returned.
- trusted. is listed only with CAP_SYS_ADMIN (xattr.c:225-228).
- Out-of-line values (type & 0x100): the value field is `{vsize=8, le64 ref}`; `get` follows the ref to `xattr_table + (ref>>16)`, offset `ref & 0xffff` (xattr.c:148-164). `listxattr` skips the value by vsize and never follows it.
- Name size 0 accepted (lists the bare prefix); vsize 0 gives an empty value; value larger than the caller buffer -> -ERANGE (xattr.c:172-176).
- Metadata blocks may be stored or compressed (per-block header); the NOX flag is not consulted.
- `xattr_id_table == NULL` -> listxattr -EOPNOTSUPP (xattr.c:40-41).

## check: inode common header read (squashfs_new_inode)
linux:fs/squashfs/inode.c:44-76. Base `{u16 type; u16 mode; u16 uid; u16 guid; u32 mtime; u32 inode_number}`, 16 bytes.
- `inode_number == 0` -> -EINVAL (inode.c:52). No upper bound, no uniqueness check, no comparison with the directory entry: the inode's own number is `i_ino`. `squashfs_iget` (inode.c:79-100) uses `iget_locked(sb, ino_number)` with the number from the directory entry as the cache key, so duplicate numbers can alias (unobserved).
- uid/guid indexes go through `squashfs_get_id` (see `## check: id table lookup`).
- mtime: `inode_set_mtime(inode, le32 mtime, 0)`; atime and ctime are set to the same seconds, 0 ns (inode.c:65-67). Unsigned: 0x80000000 and 0xffffffff are kept (`s_time_max = U32_MAX`, super.c:317-318). atime/ctime are not stored.
- mode: `i_mode = le16 mode`; any S_IFMT bit (0xf000) set -> -EIO (inode.c:68-73). The stored mode may carry only 07777; the kind comes from the type word.
- Type dispatch (inode.c:134-135): 1 DIR, 2 REG, 3 SYMLINK, 4 BLKDEV, 5 CHRDEV, 6 FIFO, 7 SOCKET, 8 LDIR, 9 LREG, 10 LSYMLINK, 11 LBLKDEV, 12 LCHRDEV, 13 LFIFO, 14 LSOCKET; others (0, 15+) -> "Unknown inode type" -EINVAL (inode.c:428-430). The type word decides; the directory entry's type is not compared at read time.
- The full type-specific struct (base included) is read again from the inode start (inode.c:131-143). `squashfs_read_metadata` continues into the next metadata block, so inode records and their headers may straddle the 8192-byte boundary.

## check: file inode read (REG_TYPE and LREG_TYPE) and holes
linux:fs/squashfs/inode.c:136-247.
- Basic (type 2, 32 bytes): base 16, start_block u32 @16, fragment u32 @20, offset u32 @24, file_size u32 @28. Extended (type 9, 56 bytes): start_block u64 @16, file_size u64 @24, sparse u64 @32, nlink u32 @40, fragment u32 @44, offset u32 @48, xattr u32 @52. Block list (u32 per block) follows.
- `fragment != 0xffffffff` and `file_size % block_size == 0` -> -EINVAL (inode.c:154-157, 210-213). Otherwise `squashfs_frag_lookup` (existing fragment sections). With 0xffffffff the offset field is ignored (fragment_block = -1, size 0, offset 0; inode.c:164-168).
- LREG: `file_size` (s64) < 0 -> -EINVAL (inode.c:200-203). A basic inode cannot express >= 2^32.
- nlink: basic regular always 1 (`set_nlink(inode, 1)`, inode.c:170); extended takes the field (0 allowed, passed to `set_nlink`). Basic directory uses its field (inode.c:256).
- `i_blocks`: basic `((size-1)>>9)+1` (inode.c:173); extended `(size - sparse + 511) >> 9` (inode.c:231-232). `sparse` is used only for st_blocks; not checked against file_size or the block list, no refusal.
- start_block has no bound check here; later block reads apply the bytes_used checks (existing section).
- Block list word: `read_blocklist_ptrs` (file.c:329-364) returns `squashfs_block_size(size)`; 0 means a sparse block: `squashfs_readpage_sparse` zero-fills the page (file.c:486-489), readahead skips it (file.c:623-625). Disk offsets accumulate only `SQUASHFS_COMPRESSED_SIZE_BLOCK(size)` (file.c:191), so holes take no space. The reader accepts zero words in basic and extended inodes alike and does not compare their count with `sparse`.
- Pages before the last block come from the block list; the tail page from the fragment when a fragment exists (file.c:480-490). A hole as the last full block, or a hole word for a short last block without fragment, reads as zeros.
- `SEEK_HOLE/SEEK_DATA` use the same zero words; implicit hole at i_size (file.c:670-760).
- A file_size larger than the blocks plus fragment cover: behaviour depends on reading past the block list (unobserved).

## check: duplicate data and flags (DUP)
- The reader has no notion of deduplication: every inode has its own start_block, block list and fragment index/offset (inode.c:147-179); inodes sharing or partially overlapping blocks or fragments read normally through the same caches.
- The superblock DUPLICATE flag (bit 6) is never read; set or clear gives identical behaviour.
- Hard links: several directory entries to one inode reference give one inode, one i_ino; nlink comes from the extended inode (basic regular always reports 1). Two different inodes with the same inode_number alias by `iget_locked` (unobserved).
- Empty file: size 0, fragment 0xffffffff, no block list; `i_blocks` formula gives 0 for the basic type.

## check: symlink inode read
linux:fs/squashfs/inode.c:299-341; symlink.c `squashfs_symlink_read_folio`.
- Basic (type 3): base 16 + nlink u32 @16 + symlink_size u32 @20 + target @24. Extended (type 10): u32 xattr index after the target (@24+size). The 24-byte header is read, then for type 10 `symlink_size` bytes are skipped and the 4-byte xattr read (inode.c:323-335).
- `symlink_size > PAGE_SIZE` -> "Corrupted symlink" and a direct `return -EINVAL` (inode.c:309-312). Exactly PAGE_SIZE (4096 on a 4K host) is accepted; 4097 and 65535 refused. Size 0 accepted.
- nlink taken from the field (inode.c:314); 0 or >1 kept.
- Target read: copies `min(size - pos, PAGE_SIZE)` bytes from (start, offset) following the header, across metadata blocks (symlink.c:71-91); the rest of the page is zeroed. No NUL needed; a NUL inside the stored bytes ends the string seen by `page_get_link` while i_size keeps the stored count.
- A symlink_size larger than the target actually stored reads the following inode-table bytes as target text (no check).
- `S_IFLNK` is added by the kernel (inode.c:318); mode normally 0777.

## check: device inode read
linux:fs/squashfs/inode.c:342-389.
- Basic (types 4, 5): base 16 + nlink u32 @16 + rdev u32 @20 = 24 bytes. Extended (11, 12): + xattr u32 @24 = 28 bytes.
- 4/11 -> `S_IFBLK`, 5/12 -> `S_IFCHR` (inode.c:352-355, 375-378); stored mode carries no type bits.
- nlink from the field (any value, 0 and 0xffffffff included). rdev decoded by `new_decode_dev(rdev)` (inode.c:358, 383): major = (rdev & 0xfff00) >> 8, minor = (rdev & 0xff) | ((rdev >> 12) & 0xfff00). rdev 0 -> 0:0; 0xffffffff -> major 0xfff, minor 0xfffff; old 16-bit forms (major<<8|minor, minor < 256) decode the same.
- `init_special_inode(inode, mode, dev)`; extended types set `i_op = squashfs_inode_ops` (listxattr). No refusal at read time apart from metadata read errors.

## check: fifo and socket inode read
linux:fs/squashfs/inode.c:390-427.
- Basic (6, 7): base 16 + nlink u32 @16 = 20 bytes. Extended (13, 14): + xattr u32 @20 = 24 bytes.
- 6/13 -> `S_IFIFO`, 7/14 -> `S_IFSOCK`; `set_nlink` from the field (0 allowed); `init_special_inode(inode, mode, 0)`; permission bits stay from the mode word.
- Type 15 and above: "Unknown inode type" -EINVAL (inode.c:428-430).

## check: export index arithmetic and parent inode
- The export table is indexed by inode_number - 1 (export.c `SQUASHFS_LOOKUP_BLOCK(ino_num - 1)`), each entry the inode reference. The reader does not verify that entry n points at the inode numbered n+1; the number inside the inode becomes i_ino (inode.c:51), so a mismatch gives a handle with a different number (unobserved).
- Directory nlink is stored (inode.c:256, 281), not derived. parent_inode is stored for directories (inode.c:264, 291), 0 for other kinds; it is used only by `get_parent` (export.c); the root's stored value is returned as is. Readdir dot/dotdot is covered by `## check: dot and dotdot`.

## check: mount failure messages and order (volume level)
- "squashfs image failed sanity check" (`insanity` label, super.c:472-473): block size > 1 MiB, block_size != 1<<block_log, root inode offset > 8192, decompressor setup failure, `directory_table_start > next_table`, `inode_table_start >= directory_table_start`. Plain `failed_mount` without that message: bad magic or version, unsupported compressor, bytes_used negative or beyond the device, block_log > 20, PAGE_SIZE > block_size ("Page size > filesystem block size" message), any table read error (messages "unable to read ... table"), root inode read error. Errors are -EINVAL unless a lower read returns another code (-EIO, -ENOMEM).
- PAGE_SIZE > block_size is tested before block_log (super.c:272-281), so a block_size below 4096 on a 4K-page host is refused before block_log is looked at.


## check: inode read entry (squashfs_iget, squashfs_read_inode)
Paths are `linux:fs/squashfs/` (v7.3). Entry: `inode.c:79 squashfs_iget` -> `iget_locked(sb, ino_number)` -> `inode.c:107 squashfs_read_inode(inode, ino)`; the root is read directly at `super.c:453` with `sblk->root_inode`.
- `ino` is a 64-bit reference: block = `ino>>16` relative to inode table start (`squashfs_fs.h:130 SQUASHFS_INODE_BLK`), offset = `ino & 0xffff` (`squashfs_fs.h:132`); absolute block = that + `msblk->inode_table` (`inode.c:111`). Root offset > 8192 is refused at mount (`super.c:289`, "insanity", -EINVAL).
- Step 1 reads the 16-byte base inode (`inode.c:122`); a metadata failure goes to `failed_read` (returns the read error, logs "Unable to read inode"). Step 2 `squashfs_new_inode` (next section). Step 3 rewinds block/offset to the inode start (`:131`), switches on `inode_type` (u16 at base offset 0, `:134`) and re-reads the whole type-specific struct from the inode start.
- Unknown type (not 1..14, so 0 and 15+): `ERROR("Unknown inode type")`, `return -EINVAL` (`:428-430`). Directory types: see the pilot section "check: directory inode read".
- After the switch: if `xattr_id != 0xffffffff` AND `msblk->xattr_id_table` is set, `squashfs_xattr_lookup` runs (`:433`); failure -> `failed_read`. Otherwise `xattr_count = 0` (`:443`): an xattr field other than 0xffffffff on an image with no xattr table is silently ignored.
- Types that carry an xattr field: LDIR(8), LREG(9), LSYMLINK(10, field after the target), LBLKDEV(11), LCHRDEV(12), LFIFO(13), LSOCKET(14). Basic types never get xattrs (`xattr_id` stays `SQUASHFS_INVALID_XATTR`, `:115`).
- `squashfs_inode_ops` (listxattr only, `:453`) is set only for the extended types (`:228,380,422`) and symlinks (`symlink.c:105`).

## check: inode base header (inode number, uid/gid, mtime, mode)
`inode.c:44 squashfs_new_inode`; base layout: type u16, mode u16, uid u16, guid u16, mtime u32, inode_number u32 (16 bytes; `squashfs_fs.h` struct squashfs_base_inode).
- inode_number: `i_ino = le32(inode_number)`; **0 -> -EINVAL** (`:51-53`). No check against `sb->inodes`, against the export table, or for uniqueness. `iget_locked(sb, ino_number)` (`:82`) keys the cache by the number the directory entry computed (pilot "inode number arithmetic"); the inode's own number then overwrites `i_ino` (`:51`).
- uid/gid: the u16 fields are **indexes** into the id table, not ids (`:55-61`). An index >= `no_ids` -> -EINVAL and the inode read fails. The id is written with `i_uid_write/i_gid_write`; no error for ids that cannot be mapped.
- mtime: `inode_set_mtime(inode, le32(mtime), 0)`; atime and ctime are set equal to mtime (`:65-67`). u32 seconds, unsigned: `s_time_min=0`, `s_time_max=U32_MAX` (`super.c:317-318`), so 0xffffffff is representable; nanoseconds always 0. The disk holds no atime/ctime.
- mode: `i_mode = le16(mode)`; **if any S_IFMT bits (0170000) are set in the on-disk mode -> -EIO** (`:71-73`); the file type comes only from `inode_type` and is OR'd in later (`S_IFREG` etc.). Only 07777 bits may be present; a mode written as a full st_mode (e.g. 0100644) makes the inode unreadable.
- `i_size` starts at 0 (`:69`).

## check: id table lookup
`id.c:32 squashfs_get_id(sb, index, &id)`: `index >= msblk->ids` (= superblock `no_ids` u16, `super.c:296`) -> `-EINVAL`. Else block = `index*4 / 8192`, offset = `index*4 % 8192` (`squashfs_fs.h:171-177`); `start = le64(id_table[block])` (absolute offset of a metadata block), then 4 bytes read through `squashfs_read_metadata` (u32 LE id; metadata block compressed or not per its header) (`id.c:45-52`). A read failure returns its error and fails the inode.
Mount side (`id.c:60 squashfs_read_id_index_table`, called `super.c:382`); every failure -> -EINVAL and mount fails ("unable to read id index table"):
- `no_ids == 0` -> EINVAL (`:74`);
- `ceil(no_ids*4/8192)*8` must equal `next_table - id_table_start` exactly (`:81`); next_table = `xattr_table` start (the xattr id table header's `xattr_table_start`) if xattrs exist, else `bytes_used` (`super.c:364,378`);
- each `table[n] < table[n+1]` with difference <= 8194 (`:96-105`); last entry `< id_table_start` with `id_table_start - table[last] <= 8194` (`:107-112`);
- `table[0]` becomes `next_table` for the export-table check (`super.c:390`).
Maximum ids 65535 (u16 field).

## check: export table (inode lookup table)
Mount: `super.c:393-408`. `lookup_table_start == 0xffffffffffffffff` -> no export support (`s_export_op` unset); the EXPORT flag bit is not consulted. Otherwise `export.c:115 squashfs_read_inode_lookup_table(sb, start, next_table, inodes)` with `next_table = id_table[0]`. Failures -> mount fails (EINVAL): `inodes == 0` (`:129`); `ceil(inodes*8/8192)*8 != next_table - lookup_table_start` (`:136`); ascending/<=8194 gap checks as for the id table (`:151-169`). On success `next_table = lookup[0]` (`super.c:406`) for the fragment-table check.
Use (NFS export only; normal path walking never uses it): `export.c:39 squashfs_inode_lookup`: `ino_num==0` or `ino_num-1 >= msblk->inodes` -> -EINVAL; block = `(n-1)*8/8192`, offset `(n-1)*8%8192`; 8-byte LE inode reference (block<<16|offset) read via metadata (`:42-62`). Entry k (1-based) = reference of inode number k. Failure -> -ENOENT dentry (`:70-76`). `get_parent` uses `squashfs_i(inode)->parent`, which is the dir inode's `parent_inode` (`inode.c:264,291`) and 0 for every other type.

## check: regular file inode (REG type 2, LREG type 9)
`inode.c:136-187` (REG, 32 bytes: base16 + start_block u32, fragment u32, offset u32, file_size u32; block list follows), `inode.c:188-247` (LREG, 56 bytes: base16 + start_block u64, file_size u64, sparse u64, nlink u32, fragment u32, offset u32, xattr u32; block list follows).
- Size: REG u32 (`:147`); LREG u64 (`:199`) stored signed, **>= 2^63 -> -EINVAL** (`:200`).
- Fragment: `fragment != 0xffffffff` -> (a) **`size & (block_size-1) == 0` -> -EINVAL** (a file with a fragment tail whose size is a multiple of the block size, size 0 included, is refused; `:154,210`); (b) `frag_offset = offset` field and `squashfs_frag_lookup(frag, &frag_blk)` (pilot: fragment table), error fails the inode. If `fragment == 0xffffffff`: `frag_blk=-1, frag_size=0, frag_offset=0` and the on-disk `offset` field is **ignored** (`:164-168`). This function does not itself check `frag < msblk->fragments` (that is in `fragment.c`, not read).
- nlink: REG always `set_nlink(1)` (`:170`, format has no field); LREG `set_nlink(le32 nlink)` (`:227`); nlink 0 is accepted.
- `start_block` REG u32 / LREG u64 (`:177,237`); not validated here.
- `i_blocks`: REG `((size-1)>>9)+1` (`:173`); LREG `(size - sparse + 511)>>9` (`:231-232`); `sparse` (u64) is used only for st_blocks, never to validate or find holes. Xattr size is added (`:440`).
- Block list: `block_list_start = block`, `offset` immediately after the fixed struct (`:178-179`). Block count = `size >> block_log` when a fragment exists, else `ceil(size/block_size)` (derived from the read path `file.c:466-493`).
- LREG xattr = u32 index (0xffffffff none) (`:226`).

## check: data block size word and sparse blocks (SPARSE)
Read path `file.c:462 squashfs_read_folio`: `index = pos >> block_log`; if `index < file_end` or no fragment -> `read_blocklist(inode, index, &block)` (`file.c:484`), which sums `SQUASHFS_COMPRESSED_SIZE_BLOCK(word)` = `word & ~(1<<24)` of the preceding blocks to find the disk offset (`file.c:185-193`, `squashfs_fs.h:115`). If the returned size is **0 the block is a hole: no disk read, zero-filled** for the whole block (or the `expected` tail bytes for the last block without fragment) (`squashfs_readpage_sparse` -> `squashfs_copy_cache(folio, NULL, expected, 0)`, `file.c:456-460,488-489`). A hole consumes 0 bytes on disk. Bit 24 set = uncompressed (`squashfs_fs.h:118`). A word of exactly 0x1000000 (bit 24 only) also has masked size 0; it is NOT a hole: the word is non-zero and `squashfs_read_data` refuses length 0 with -EIO (`block.c:299-306,351`). Pages beyond `i_size` are zero-filled (`file.c:476-478`). The `sparse` field of LREG plays no role in reads. An all-hole file never reads `start_block`.

## check: duplicate files (DUP)
The reader has no notion of duplicates: each inode decodes `start`, `block_list_start`, `fragment`/`offset` independently (`inode.c:174-180,234-240`). Two inodes pointing to the same `start_block`/block list (and the same fragment/offset) simply read the same bytes; nothing detects or rejects overlap. A hard link is a single inode referenced by several directory entries; REG nlink is always 1 in the VFS, LREG nlink is the stored value.

## check: symlink inode (SYMLINK 3, LSYMLINK 10)
`inode.c:299-341`; layout: base16 + nlink u32 + symlink_size u32 (24 bytes), then `symlink_size` target bytes (no NUL); LSYMLINK adds xattr u32 after the target.
- Both types are decoded with `struct squashfs_symlink_inode` (nlink, symlink_size) (`:301-306`).
- `i_size = symlink_size`; **> PAGE_SIZE -> "Corrupted symlink", `return -EINVAL`** (`:308-312`; PAGE_SIZE 4096 on x86, so 4096 is allowed, 4097 refused). This return skips the `failed_read` message.
- `set_nlink(le32 nlink)` (`:314`); target pointer `start = block`, `offset` = after the 24 fixed bytes (`:319-320`).
- LSYMLINK: skips `i_size` bytes (`squashfs_read_metadata(NULL, ..., i_size)`), reads the xattr u32 (`:323-335`); errors fail the inode.
- Target read `symlink.c:33 squashfs_symlink_read_folio`: copies `min(i_size - pos, PAGE_SIZE)` bytes, crossing metadata blocks as needed (`:41,71-91`); read failure returns its error. Bytes after the target up to the page end are zeroed (`:86`). No check for NUL inside or for empty target; behaviour of an empty target in the VFS is `unobserved`.
- `S_IFLNK` OR'd into mode; permission bits used as stored.

## check: block and character device inodes (DEV 4/5, 11/12)
`inode.c:342-389`. BLKDEV(4)/CHRDEV(5): base16 + nlink u32 + rdev u32 (24 bytes). LBLKDEV(11)/LCHRDEV(12): + xattr u32 (28 bytes).
- Mode: `S_IFBLK` (4,11) or `S_IFCHR` (5,12) OR'd into the stored permission bits (`:352-355,375-378`).
- nlink = stored u32 (`:356,381`). `rdev = le32(rdev)` is decoded with `new_decode_dev(rdev)` (`:357,383`), the kernel's "new" encoding: major = `(dev & 0xfff00) >> 8`, minor = `(dev & 0xff) | ((dev >> 12) & 0xfff00)` (`include/linux/kdev_t.h`, from memory, not re-read: hypothesis for the exact masks). Not the old 8:8 encoding. Examples: 8:0 -> 0x800, 1:3 -> 0x103.
- `init_special_inode(inode, mode, devnum)` sets `i_rdev`; the value is not validated (major 0 allowed). No size.
- Extended types also take xattr (`:379`).

## check: fifo and socket inodes (IPC 6/7, 13/14)
`inode.c:390-427`. FIFO(6)/SOCKET(7): base16 + nlink u32 (20 bytes). LFIFO(13)/LSOCKET(14): + xattr u32 (24 bytes). Mode `S_IFIFO` (6,13) / `S_IFSOCK` (7,14) OR'd; nlink stored; `init_special_inode(inode, mode, 0)` so rdev 0 (`:404,424`). No other validation.

## check: xattr id table and key lookups
Mount (`super.c:360-378`): `xattr_id_table_start == 0xffffffffffffffff` -> no xattrs, `next_table = bytes_used`. Else `xattr_id.c:58 squashfs_read_xattr_id_table(table_start)`: reads the 16-byte header {xattr_table_start u64, xattr_ids u32, unused u32} at `table_start` (`:68-74`); `xattr_ids == 0` -> -EINVAL (`:79`); `ceil(ids*16/8192)*8` must equal `bytes_used - (table_start+16)` exactly (`:89-93`), i.e. the xattr id index table is the last thing in the image and ends at `bytes_used`; entries ascending, gaps <= 8194, last < table_start with gap <= 8194 (`:108-124`); header `xattr_table_start` < `table[0]` (`:126`). Failure: "unable to read xattr id index table", mount fails (the ENOTSUPP exception at `super.c:375` is not produced by this function when CONFIG_SQUASHFS_XATTR is on). `next_table = xattr_table` feeds the id-table check.
Per inode (`xattr_id.c:28 squashfs_xattr_lookup`, from `inode.c:433`): `index >= xattr_ids` -> -EINVAL (inode read fails); block = `index*16/8192`, offset `index*16%8192`; 16-byte entry {xattr u64 ref = block<<16|offset into the xattr table, count u32, size u32} (`:41-50`); stores `xattr_count`, `xattr_size` (only used for `i_blocks`), `xattr` ref (`inode.c:434-441`).
Listing (`xattr.c:26 squashfs_listxattr`): start = `(ref>>16) + xattr_table`, offset = `ref & 0xffff`; no id table -> -EOPNOTSUPP (`:40`); loops `count` entries: {type u16, size u16} + name (size bytes, no prefix, no NUL) + {vsize u32} + value (`:50-96`). Type: low byte prefix id 0 user, 1 trusted, 2 security (`squashfs_fs.h:98-102`), bit 8 (256) = value out of line; **any other bit or prefix id -> unrecognised, entry silently skipped** (`xattr.c:246-262`); trusted listed only with CAP_SYS_ADMIN (`:225-228`); buffer too small -> -ERANGE (`:62`).
Get (`xattr.c:105 squashfs_xattr_get`): match = same prefix id, same name length, same bytes; first match wins. OOL: the in-entry value is {vsize=8, u64 ref}; the real {vsize u32, value} is read from `(ref>>16)+xattr_table`, `ref&0xffff` (`:148-164`). Not found -> -ENODATA (`:195`); `vsize > buffer_size` -> -ERANGE (`:173`). Only user., trusted., security. are served (`xattr.c:265-270`); `system.*` (ACLs) and others are never exposed.

## check: superblock fields used by the inode readers
`super.c:180-470`. Mount checks in order: magic (`:234`); major==4 and minor<=0 (`:158-167`); compression supported; `bytes_used <= device size` (`:259`); `block_size <= 1 MiB` (`:265`); `PAGE_SIZE <= block_size` (`:272`); `block_log <= 20` (`:280`); `block_size == 1<<block_log` (`:284`); root offset <= 8192 (`:289`). Table chain: id index table ends at xattr_table (or bytes_used); export table ends at `id_table[0]`; fragment table ends at `lookup[0]` or `id[0]`; `directory_table <= next_table` (`:435`); `inode_table < directory_table` (`:441`). Counts used: `inodes` u32 (export bound only), `no_ids` u16, `fragments` u32. The `inodes` count is **not** compared with the real number of inodes. Flags are informational (pilot). The root goes through `squashfs_read_inode`, so a root with inode_number 0, a bad uid index or S_IFMT bits in its mode fails the mount; a non-directory root: `unobserved`.


## check: regular file read path (read_folio, readahead)
Source `linux` v7.3. Pointers are `linux:fs/squashfs/<file>:line symbol`.
- Entry: inode read sets `i_data.a_ops = &squashfs_aops` (inode.c:181 REG, 241 LREG); `squashfs_aops` = `.read_folio = squashfs_read_folio`, `.readahead = squashfs_readahead` (file.c:770-773); `read_iter = generic_file_read_iter` (file.c:777).
- `squashfs_read_folio` (file.c:462): data block number `index = folio->index >> (block_log - PAGE_SHIFT)`; `file_end = i_size >> block_log`; `expected = (index == file_end) ? (i_size & (block_size-1)) : block_size` (file.c:466-470).
- Guard: page index >= ceil(i_size/PAGE_SIZE): no read, page zero-filled, success (file.c:476-478, 498-500).
- Branch: `index < file_end` OR `fragment_block == SQUASHFS_INVALID_BLK` (-1LL) -> block-list path; else (`index == file_end` and the inode has a fragment) -> `squashfs_readpage_fragment` (file.c:480-493).
- Block-list path: `res = read_blocklist(inode, index, &block)`; `res < 0` -> page zero-filled, not uptodate, error returned (file.c:484-486, 498-502). `res == 0` -> sparse (see `check: sparse (zero-size) data blocks`). Else `squashfs_readpage_block(folio, block, res, expected)` (file.c:491), implemented in file_cache.c or file_direct.c (see `check: FILE_CACHE versus FILE_DIRECT (file data)`).
- `res` is `squashfs_block_size(word)`: the raw 32-bit word INCLUDING bit 24 (uncompressed flag); `-EIO` if `word >> 25 != 0` (squashfs_fs.h:120-124 squashfs_block_size). The mask/bit-24 rules are in the pilot's `check: data block size word`.
- Data address of block n = `start_block` + sum of `SQUASHFS_COMPRESSED_SIZE_BLOCK(word)` of blocks 0..n-1 (file.c:185-192 read_indexes, 292 `cur_data_block += res`): blocks are contiguous, back to back from `start_block` (REG u32 inode.c:177, LREG u64 inode.c:237); no per-block offset on disk.
- No check that the block list length matches `file_size`/`block_size`: list words are read by index from `block_list_start`/`offset` (inode.c:178-179, 238-239). A too-short list reads into the following inode bytes (`squashfs_read_metadata` crosses metadata blocks, cache.c:437-481); running off the inode table -> `-EIO` (cache.c:454-460; offset >= 8192 -> -EIO, 449-450). `unobserved`: any explicit length check (none found in file.c/inode.c).
- Short last block without a fragment (`fragment == 0xFFFFFFFF`, `i_size % block_size != 0`): the last block is in the list; its decompressed size must match `expected` (direct: `res != expected` -> -EIO file_direct.c:83-86; cache: `squashfs_fill_page` returns `copied == avail`, false -> page not uptodate -> EIO, file.c:374-389, 424-427).
- Tail of last page zeroed (file_direct.c:88-94; file.c:383).
- Readahead (file.c:574-668): same `expected`; skip if `readahead_pos >= i_size` (611); fragment tail -> `squashfs_readahead_fragment` (614-621); `bsize = read_blocklist(...)`; **`bsize == 0` (sparse) -> `skip_pages`**, pages left not uptodate and filled later by `read_folio` (623-625); negative `bsize` is not tested there and goes to `squashfs_read_data` (same -EIO guard block.c:351); pages become uptodate only when `res == expected` (636).
- All failures end as non-uptodate pages -> userspace `EIO`; `ERROR("Failed to read block 0x%llx")` (block.c:380); mount option `errors=panic` panics (block.c:381-382).

## check: block list and block size words (read_indexes)
- Block list = `__le32` words directly after the fixed inode part (declared `__le16 block_list[]`, squashfs_fs.h:346 REG, 363 LREG), read with `squashfs_read_metadata(..., blocks << 2)` (file.c:177).
- `read_indexes` (file.c:162-202): chunks of `PAGE_SIZE >> 2` words; each word -> `squashfs_block_size` (bits 25..31 set -> -EIO, 186-190); adds `SQUASHFS_COMPRESSED_SIZE_BLOCK(size)` = `size & ~(1<<24)` (squashfs_fs.h:115-116). A hole (0) adds 0. A word 0x01000000 also adds 0 but is NOT a hole (see below).
- `read_blocklist_ptrs` (file.c:329-364): `fill_meta_index` then `read_indexes` for the remainder, then reads the 4-byte word of block `index`.
- Datablock read `squashfs_read_data` with nonzero `length`: `compressed = !(length & 1<<24)`, `length &= ~(1<<24)` (block.c:299-306). Guard `length <= 0 || length > output->length || index+length > bytes_used` -> -EIO (block.c:351-355). So a word of exactly 0x01000000 is "not sparse" to `read_blocklist` but gives length 0 -> -EIO. A block ending past `bytes_used` -> -EIO.
- `output->length`: FILE_CACHE entry = block_size (`squashfs_cache_init("data", SQUASHFS_READ_PAGES, block_size)` super.c:330-331); FILE_DIRECT = `expected` (file_direct.c:70-71; page_actor.c:128 `length ? : pages*PAGE_SIZE`). So under FILE_DIRECT a stored size larger than `expected` is refused at the length guard.
- Uncompressed (bit 24 set): `copy_bio_to_actor` copies `length` bytes (block.c:371); compressed: `thread_ops->decompress` (364-369), `msblk->stream == NULL` -> -EIO (365-368).
- Nothing about the block list is checked at mount; every fault shows at first read of that file.

## check: sparse (zero-size) data blocks
- Block-list word 0 = hole of `block_size` zero bytes, no data stored. `read_blocklist` returns 0 -> `squashfs_readpage_sparse` -> `squashfs_copy_cache(folio, NULL, expected, 0)` (file.c:488-489, 456-460): `avail = 0` (411), zero-fill (383), uptodate since `copied == avail` (388, 427).
- Applies to any list block incl. the last non-fragment block; `expected` limits zero-fill to the file tail (468-470).
- A hole adds 0 to the data offset (file.c:191): the next stored block starts where the previous stored block ended.
- The fragment tail is never sparse (fragment path does not read the list).
- LREG `sparse` field (u64, squashfs_fs.h:358; offset 32 in the inode: base 16 + start_block 8 + file_size 8): used ONLY for `i_blocks = (i_size - sparse + 511) >> 9` (inode.c:231-232). Not validated against the number of zero words or against `file_size`; no effect on file contents; `sparse > file_size` is not refused (negative intermediate, no guard). REG has no such field: `i_blocks = ((i_size-1)>>9)+1` (inode.c:173).
- SEEK_HOLE/SEEK_DATA (`seek_hole_data`, file.c:670-749): word 0 = hole, nonzero = data (0x01000000 counts as data); offset >= i_size -> -ENXIO (681-682); fragment tail is data, implicit hole at EOF (685-692, 744); list scanned `SQUASHFS_SCAN_INDEXES` = 1024 words per read (squashfs_fs.h:152; file.c:713-736).

## check: fragment tail read (file data side)
- Used when `fragment_block != -1` and block index == `file_end` (file.c:480-481, 614-615). `squashfs_get_fragment(sb, fragment_block, fragment_size)` -> `squashfs_cache_get(fragment_cache, ...)` (cache.c:488-495) -> `squashfs_read_data` with the fragment table's size word (cache.c ~199 `entry->length = squashfs_read_data`). A fragment size word of 0 would take the METADATA branch (block.c:299, 307-350, 2-byte header); effect for a malformed table `unobserved`.
- Copies `expected` bytes from `fragment_offset` of the decompressed fragment (file.c:449-450; readahead 533-536). If `fragment_offset + expected` exceeds the decompressed fragment length the copy is short -> page not uptodate -> EIO (424-427, 536-537).
- Inode-read guards (also pilot `check: inode fragment fields (reg and lreg)`): `fragment != 0xFFFFFFFF` and `i_size & (block_size-1) == 0` -> `-EINVAL` (inode.c:154-157 REG, 210-213 LREG): a file whose size is an exact multiple of the block size must not carry a fragment. `squashfs_frag_lookup`: `fragment >= msblk->fragments` -> -EIO (fragment.c:43-44); returns `squashfs_block_size(entry.size)` and `entry.start_block` (55-56); negative -> inode read fails (inode.c:160-163).
- `fragment_offset` (REG u32 squashfs_fs.h:344, LREG 361) is not bounded at inode read.

## check: file sizes (32-bit REG, 64-bit LREG, at and past 2^32)
- REG `file_size` `__le32` (squashfs_fs.h:345) -> `i_size` (inode.c:147): max 4 GiB-1. LREG `__le64` (squashfs_fs.h:357) -> `i_size`; `i_size < 0` (bit 63) -> `-EINVAL` (inode.c:199-203). A file of 2^32 bytes or more must use LREG; the reader accepts LREG for small files too (no check).
- No size limit check beyond sign; `sb->s_maxbytes = MAX_LFS_FILESIZE` is used only in llseek (super.c:316; file.c:767). Indexes are `int` (file.c:466-467, `read_blocklist(inode, int index, ...)`). Documented design limit 1.75 TiB (file.c:22-25).
- `i_size` drives only `file_end` and `expected`; the number of list words is never compared with it.
- 64-bit math for `i_blocks` (inode.c:231).
- Directory `file_size` (16/32-bit) is not file data (see directory sections).

## check: large file index cache (meta_index)
- `fill_meta_index` (file.c:229-322) caches block index -> (data offset, list position). `SQUASHFS_META_INDEXES` = 8192/4 = 2048, `META_ENTRIES` 127, `META_SLOTS` 8, `CACHED_BLKS` 8 (squashfs_fs.h:205-211). `skip = min(7, blocks/((127+1)*2048) + 1)` (file.c:216-221, 233): 1 below 262144 blocks.
- Lazily allocated (file.c:99-117); allocation failure -> `ERROR("Failed to allocate meta_index")`, falls back to linear scan (250-253, 308-317). Read error while growing a slot frees the slot and returns the error (281-289).
- Performance only; results identical to linear scan. It is exercised only for block index >= 2048 (file.c:245 `index /= META_INDEXES * skip`; `while (offset < index)` skipped otherwise), i.e. files above 256 MiB at 128 KiB blocks.

## check: FILE_CACHE versus FILE_DIRECT (file data)
- Kconfig `choice "File decompression options"`: `SQUASHFS_FILE_CACHE` first (default, Kconfig:41-45) and `SQUASHFS_FILE_DIRECT` (Kconfig:47-53). Makefile builds `file_cache.o` or `file_direct.o` (Makefile:9-10). `SQUASHFS_READ_PAGES` = `msblk->max_thread_num` for FILE_CACHE else 0 (squashfs.h:17-20), size of the "data" cache.
- FILE_CACHE (file_cache.c:21-36): `squashfs_get_datablock` (cache.c:503-510) decompresses the whole block into a cache entry (length block_size); `buffer->error` -> `ERROR("Unable to read page...")`, error returned (26-30); else `squashfs_copy_cache(folio, buffer, expected, 0)` (file.c:392-433) fills all pages of the block not yet uptodate. Decompressed length shorter than `expected` -> pages beyond not uptodate -> EIO (424-427); longer (up to block_size) is accepted, only `expected` bytes copied.
- FILE_DIRECT (file_direct.c:22-124): decompress into page cache pages; `res < 0` -> error; **`res != expected` -> -EIO (83-86)**: decompressed size must equal `expected` exactly. Page actor length = `expected` (70).
- Difference: a final block decompressing to MORE than `expected` is tolerated by FILE_CACHE, refused by FILE_DIRECT; a block shorter than `expected` fails both. Fragment reads go through the fragment cache in both (file.c:436-454, 505-572).
- Readahead decompresses directly with a page actor regardless of the choice (file.c:627-632), same `res == expected` strictness (636).
- Which choice the Phase 2 reference kernel uses: `unobserved`.

## check: id table lookup (uid / gid)
- `squashfs_new_inode` (inode.c:44-76): `i_ino = inode_number`; `i_ino == 0` -> -EINVAL (51-53). `uid`, `guid` are 16-bit INDEXES into the id table (squashfs_fs.h:274-275) resolved by `squashfs_get_id` (inode.c:55-61); failure aborts the inode read (`ERROR("Unable to read inode 0x%llx")`, 447-449).
- `squashfs_get_id` (id.c:32-54): `index >= msblk->ids` -> -EINVAL (42-43); `block = index*4/8192`, `offset = index*4 % 8192` (`SQUASHFS_ID_BLOCK`, `SQUASHFS_ID_BLOCK_OFFSET`); `start = id_table[block]` (45); 4 bytes via `squashfs_read_metadata` (47) -> `*id = le32_to_cpu` (52); `i_uid_write`/`i_gid_write` (inode.c:63-64). `msblk->ids = sblk->no_ids` (u16, super.c:296).
- Mount check `squashfs_read_id_index_table` (id.c:60-115): `no_ids == 0` -> -EINVAL (74); `length = ceil(no_ids*4/8192)*8`; `length != next_table - id_table_start` -> -EINVAL (81); read via `squashfs_read_table` (84; uncompressed bytes, cache.c:515); consecutive entries strictly increasing and <= 8192+2 apart (96-105); last entry `< id_table_start` and within 8194 (107-112). Failure -> mount fails (super.c:382-388).
- `next_table` = `xattr_table` if there is an xattr id table, else `bytes_used` (super.c:363-365, 378): the id index array must end exactly at the next table start.
- Mode: `inode->i_mode & S_IFMT` nonzero after assigning the on-disk `mode` -> -EIO (inode.c:68-73): the 16-bit `mode` must hold permission bits only; the file type comes from `inode_type`.

## check: inode times (mtime, atime, ctime)
- `inode_set_mtime(inode, le32_to_cpu(mtime), 0)`, atime and ctime = mtime (inode.c:65-67). Unsigned 32-bit seconds; `s_time_min = 0`, `s_time_max = U32_MAX` (super.c:317-318). No guard or clamp over 0..2^32-1. Nanoseconds 0. Superblock `mkfs_time` (squashfs_fs.h:244) is not used for any decision.

## check: inode type dispatch and per-type fields (read side)
- `squashfs_read_inode` (inode.c:107-450): `block = (ino >> 16) + inode_table`, `offset = ino & 0xffff` (111-112; squashfs_fs.h:130-132); base inode read first (122-134), then the typed struct re-read from the same place (131-132). Offset >= 8192 -> -EIO (cache.c:449-450).
- Types: DIR 1, REG 2, SYMLINK 3, BLKDEV 4, CHRDEV 5, FIFO 6, SOCKET 7, LDIR 8, LREG 9, LSYMLINK 10, LBLKDEV 11, LCHRDEV 12, LFIFO 13, LSOCKET 14 (squashfs_fs.h:79-92). **Any other type -> `ERROR("Unknown inode type %d in squashfs_iget!")`, -EINVAL** (inode.c:428-430). The VFS file type comes ONLY from `inode_type` (inode.c:172, 230, 260, 285, 318, 353-355, 377-378, 400-402, 418-420).
- Base fields: `inode_number`, `mode`, mtime, uid/guid (id table) (inode.c:51-69); base 16 bytes (squashfs_fs.h:270-277).
- `nlink`: REG uses fixed 1 (inode.c:170); LREG 227, DIR 256, LDIR 281, symlinks 314, dev 356/381, ipc 403/423 read the on-disk value (`set_nlink`; 0 marks a deleted inode in VFS semantics; `unobserved`).
- Xattr index present only on LREG (226), LDIR (280), LSYMLINK (334), LBLKDEV/LCHRDEV (379), LFIFO/LSOCKET (421); basic types leave it 0xFFFFFFFF (115, 433).
- `iget_locked(sb, inode_number)` keys the inode cache by `inode_number` (82): two inodes with the same number collide, the second lookup returns the first (89-90). Directory inode-number arithmetic: pilot `check: inode number arithmetic`. Directories: pilot `check: directory inode read (DIR_TYPE and LDIR_TYPE)`.

## check: symlink inode and target read (SYMLINK, LSYMLINK)
- Struct: base 16 + `nlink` u32 + `symlink_size` u32 (offset 20), then the target bytes, not NUL-terminated (squashfs_fs.h:323-333). LSYMLINK: target then a 4-byte xattr index (inode.c:323-335, the reader skips `i_size` bytes then reads it).
- `i_size = symlink_size`; `i_size > PAGE_SIZE` -> `ERROR("Corrupted symlink")`, -EINVAL (inode.c:308-312): limit 4096 on 4 KiB pages; `>` so exactly PAGE_SIZE is accepted. `start`/`offset` point just after the 24-byte header (inode.c:319-320).
- `squashfs_symlink_read_folio` (symlink.c:33-98): `length = min(i_size - index, PAGE_SIZE)`; skips `index` bytes (52-62); copies across metadata blocks via `squashfs_cache_get(block_cache, block, 0)` and `entry->next_index` (71-91); zero fill after `length` (85-86); errors -> `ERROR("Unable to read symlink")` and the read fails (73-79).
- `get_link = page_get_link` (symlink.c:105-108); `inode_nohighmem`, `squashfs_symlink_aops` (inode.c:316-317). Size 0 target: no squashfs check; VFS behaviour `unobserved`.
- Mode: S_IFMT bits in `mode` -> -EIO (inode.c:72-73); permission bits not interpreted.

## check: device inode (BLKDEV, CHRDEV, LBLKDEV, LCHRDEV)
- Struct: base 16 + `nlink` u32 + `rdev` u32 = 24 bytes; extended adds `xattr` u32 = 28 bytes (squashfs_fs.h:300-321). Types 4/11 -> `S_IFBLK`, 5/12 -> `S_IFCHR` (inode.c:342-389).
- `init_special_inode(inode, mode, new_decode_dev(rdev))` (inode.c:358, 383). `new_decode_dev(dev)`: `major = (dev & 0xfff00) >> 8`, `minor = (dev & 0xff) | ((dev >> 12) & 0xfff00)` (include/linux/kdev_t.h:46-50): bits 8-19 major, 0-7 minor low, 20-31 minor high. rdev 0 -> 0:0, no refusal. No existence check.
- Extended type sets `i_op = &squashfs_inode_ops` (listxattr) (inode.c:380).

## check: FIFO and SOCKET inodes (IPC)
- Struct: base 16 + `nlink` u32 = 20 bytes; lipc adds `xattr` = 24 bytes (squashfs_fs.h:279-298). FIFO 6/LFIFO 13 -> `S_IFIFO`, SOCKET 7/LSOCKET 14 -> `S_IFSOCK` (inode.c:390-427); `init_special_inode(inode, mode, 0)` (404, 424); nothing else read; extended reads xattr (421) and sets `i_op` (422).

## check: xattr id table and xattr lookup at inode read
- Mount (super.c:362-379): `xattr_id_table_start == -1` (`SQUASHFS_INVALID_BLK`) -> no xattrs, `next_table = bytes_used` (363-365). Else `squashfs_read_xattr_id_table` (369-371); on error the mount FAILS unless `-ENOTSUPP` (375; v7.3's helper does not return it itself: `unobserved`).
- `squashfs_read_xattr_id_table` (xattr_id.c:58-132): reads the 16-byte header `{u64 xattr_table_start; u32 xattr_ids; u32 unused}` (squashfs_fs.h:447-451) with `squashfs_read_table` (68); `xattr_ids == 0` -> -EINVAL (79-80); `len = ceil(xattr_ids*16/8192)*8` (82); **`len != bytes_used - (table_start + 16)` -> -EINVAL (89-93)**: the index array follows the header directly and ends at the end of the image; entries strictly increasing, <= 8194 apart (108-117); last entry `< table_start` within 8194 (119-124); `xattr_table_start >= table[0]` -> -EINVAL (126-129).
- Id entry `squashfs_xattr_id` 16 bytes `{u64 xattr (blk<<16|offset, relative to xattr_table_start); u32 count; u32 size}` (squashfs_fs.h:441-445), read by `squashfs_xattr_lookup` (xattr_id.c:28-52): `index >= msblk->xattr_ids` -> -EINVAL (38-39); `block = index*16/8192` (squashfs_fs.h:186-192); outputs at 48-50.
- Inode side (inode.c:433-443): lookup only `if (xattr_id != 0xFFFFFFFF && msblk->xattr_id_table)`; failure aborts the inode read (438-439); else `i_blocks += ((xattr_size-1)>>9)+1` (440-441). With no xattr id table an inode's xattr index is silently ignored (442-443).
- `size` only feeds `i_blocks`; `count` is how many entries the reader iterates; neither is cross-checked with the data.
- Table order from the mount chain: xattr -> id -> lookup -> fragment -> directory (super.c:362-438, `next_table` = first index entry of the previous table; `directory_table > next_table` -> insanity 435-438).

## check: xattr list and get (xattr.c)
- Entry `{u16 type; u16 size; char name[size]}` then `{u32 vsize; char value[vsize]}` (squashfs_fs.h:430-439). `type & 0xff` prefix index 0 user, 1 trusted, 2 security; bit 8 (256) = value out of line. The name excludes the prefix.
- Start: `start = (xattr >> 16) + xattr_table`, `offset = xattr & 0xffff` (xattr.c:32-34, 110-112; squashfs_fs.h:141-143).
- listxattr (xattr.c:26-102): `xattr_id_table == NULL` -> -EOPNOTSUPP (40-41). Handler lookup `squashfs_xattr_handler(type)` (56): bits outside 0x1ff or prefix index > 2 -> no handler, entry skipped silently (246-262, 77-83). `trusted.` listed only with `CAP_SYS_ADMIN` (225-233). Buffer too small -> -ERANGE (62-65). OOL entries: inline vsize is 8 and skipped (88-96).
- getxattr (xattr.c:105-200): match when `prefix == name_index && name_size == name_len && strncmp == 0` (136, 145-146); for OOL, reads the u64 reference and jumps to `xattr_table + blk`, `offset` (148-164) to read the real `vsize` + value (166-171); `vsize > buffer_size` -> -ERANGE (173-175); no match -> -ENODATA (195). First match wins (182); list prints duplicates.
- Handlers user/trusted/security only (xattr.c:265-270; `sb->s_xattr` super.c:361). `count`, sizes not cross-checked; reading past the data gives -EIO from `squashfs_read_metadata`.

## check: export table (lookup table, EXPORT flag)
- Mount (super.c:393-408): `lookup_table_start == -1` -> none (394-395). Else `squashfs_read_inode_lookup_table(sb, start, next_table, inodes)` (398-399); failure -> mount fails (400-404); success sets `sb->s_export_op` (408). **The superblock EXPORT flag (bit 7) is never consulted**; presence is decided only by `lookup_table_start != -1` (super.c:393-408; see pilot `check: superblock flags are informational`).
- Table checks (export.c:115-172): `inodes == 0` -> -EINVAL (129-130); `length = ceil(inodes*8/8192)*8`; **`length != next_table - lookup_table_start` -> -EINVAL (136-137)** with `next_table` = `id_table[0]` (super.c:390), so the lookup index array ends exactly where the id table's first metadata block begins; entries strictly increasing <= 8194 apart (151-161); last entry `< lookup_table_start` within 8194 (163-169).
- Entry: u64 inode reference indexed by `inode_number - 1` (export.c:42-43); `ino_num == 0 || ino_num-1 >= inodes` -> -EINVAL (50-51). Used only for NFS handles (`fh_to_dentry`, `fh_to_parent`, `get_parent`; export.c:82-109; parent from DIR/LDIR `parent_inode`, inode.c:264, 291; `fh_type` must be `FILEID_INO32_GEN[_PARENT]`, `fh_len >= 2`, 85-87). Ordinary open/read/readdir never use it; entries are not verified at mount.

## check: superblock fields feeding file data and id/inode reads
- `bytes_used > bdev_nr_bytes` -> mount fails (super.c:258-261); data read bound `index + length > bytes_used` -> -EIO (block.c:351-352); metadata `index + 2 > bytes_used` -> -EIO (block.c:315-318).
- `inodes` (super.c:294) only feeds export-table size/bounds; not compared with the real inode count. `no_ids` (296) bounds uid/gid indexes. `fragments` bounds fragment indexes. `inode_table_start >= directory_table_start` -> insanity (super.c:441-444). `root_inode` offset > 8192 -> insanity (289-290). `mkfs_time` unused. major/minor mismatch -> mount fails (`supported_squashfs_filesystem`, super.c:152-167).
- Table checks run in order xattr id, id, lookup, fragment; first failure aborts the mount (super.c:362-431).


## check: CONFIG_SQUASHFS_XATTR off
- Kconfig: `config SQUASHFS_XATTR` bool, depends on SQUASHFS, no default line (so n) [linux:fs/squashfs/Kconfig:142]. Makefile builds xattr.o and xattr_id.o only if set [linux:fs/squashfs/Makefile:14].
- Off: stubs in xattr.h [linux:fs/squashfs/xattr.h:16-41]. `squashfs_read_xattr_id_table` reads only the 16-byte header with squashfs_read_table, stores xattr_table_start, leaves xattr_ids untouched, logs "Xattrs in filesystem, these will be ignored" and returns ERR_PTR(-ENOTSUPP) [xattr.h:17-31].
- super.c treats -ENOTSUPP as non-fatal: errorf "unable to read xattr id index table" is still emitted, xattr_id_table = NULL, mount continues; next_table = msblk->xattr_table (read from the header) [linux:fs/squashfs/super.c:369-378]. Any other error -> failed_mount.
- Off: `squashfs_xattr_lookup` returns 0 and does nothing; `squashfs_listxattr` and `squashfs_xattr_handlers` are `#define`d NULL [xattr.h:33-40]. Inode read skips the lookup because xattr_id_table is NULL, xattr_count = 0 [linux:fs/squashfs/inode.c:433,443]. Result: all inodes mount, no xattr visible (VFS default errors for list/get: unobserved).
- When off, a header that cannot be read (beyond bytes_used / I/O error) still fails the mount; the ids==0, exact-length and ordering checks below are NOT run.

## check: xattr id table at mount (superblock xattr_id_table_start)
- `sb->s_xattr = squashfs_xattr_handlers` is set first [super.c:361]. xattr_id_table_start == SQUASHFS_INVALID_BLK (-1LL, all ones) [linux:fs/squashfs/squashfs_fs.h:40] means no xattrs: next_table = bytes_used, jump to id table, xattr_id_table stays NULL [super.c:362-366]. Only that exact value is the sentinel; any other value is read as a table.
- Otherwise `squashfs_read_xattr_id_table(sb, start, &msblk->xattr_table, &msblk->xattr_ids)` [super.c:369-370]. IS_ERR -> errorf, xattr_id_table reset to NULL, and unless the error is -ENOTSUPP the mount fails with that errno [super.c:371-376].
- On success next_table = xattr_table (header field xattr_table_start); it is the bound handed to the id table reader [super.c:378-382]. Order in super.c: xattr table, then id table, then inode lookup table, then fragment table, so an xattr failure precedes the others. (The id/lookup check bodies are in the pilot's sections / not re-read here.)
- Superblock field xattr_id_table_start: __le64 at offset 56 [squashfs_fs.h:256, per stubs]. The NO_XATTRS flag is not consulted on this path (no flag test in super.c:360-378).

## check: xattr id table header and index (squashfs_read_xattr_id_table)
Header `struct squashfs_xattr_id_table`: xattr_table_start __le64 @0, xattr_ids __le32 @8, unused __le32 @12 (16 bytes) [squashfs_fs.h:447-451]. Read uncompressed: squashfs_read_table calls squashfs_read_data with length|SQUASHFS_COMPRESSED_BIT_BLOCK (the "stored" flag), no 2-byte metadata header [linux:fs/squashfs/cache.c:515-552]. `unused` is never read. Guards, in order [linux:fs/squashfs/xattr_id.c:68-131]:
1. Read of 16 bytes at table_start fails -> that error [68-70].
2. xattr_ids == 0 -> -EINVAL ("always at least one xattr id") [79-80].
3. indexes = ceil(xattr_ids*16/8192); len = indexes*8 (SQUASHFS_XATTR_BLOCKS / _BLOCK_BYTES) [82-83; squashfs_fs.h:186-199]; 16 = sizeof(struct squashfs_xattr_id), computed in u64.
4. start = table_start+16; end = msblk->bytes_used; len must equal end-start exactly, else -EINVAL [89-93]. So header + index array must be the LAST thing in the image, ending at bytes_used; any trailing bytes or a later table fail the mount.
5. Index array (len bytes) read at start; read error propagates [95-97].
6. For n in 0..indexes-2: table[n] < table[n+1] and table[n+1]-table[n] <= 8192+2 (SQUASHFS_METADATA_SIZE + SQUASHFS_BLOCK_OFFSET), else -EINVAL [108-117; squashfs_fs.h:19-20].
7. table[indexes-1] < table_start and table_start - table[indexes-1] <= 8194, else -EINVAL [119-124].
8. header xattr_table_start < table[0], else -EINVAL [126-129].
Consequence: id metadata blocks lie between the xattr data and the 16-byte header; xattr data starts strictly before the first id block. The count xattr_ids is checked only through the index length (item 4), not against the real number of id entries.

## check: xattr id lookup (squashfs_xattr_lookup)
- Called from squashfs_read_inode with the inode's xattr index [linux:fs/squashfs/inode.c:433-437].
- index >= msblk->xattr_ids (unsigned) -> -EINVAL [xattr_id.c:38-39].
- block = index*16 / 8192; offset = index*16 % 8192 [squashfs_fs.h:188-192]; start_block = le64 table[block] (absolute offset of a metadata block); reads 16 bytes `struct squashfs_xattr_id` {xattr __le64 @0, count __le32 @8, size __le32 @12} with squashfs_read_metadata (may cross into the next block) [xattr_id.c:41-44; squashfs_fs.h:441-445]. Error -> returned, the inode read fails.
- Outputs: xattr (u64 reference), size (total bytes of this inode's xattr data, used only for i_blocks), count (entry count) [xattr_id.c:48-50]. No validation of count, size or reference here.

## check: inode xattr reference and invalid sentinel
- SQUASHFS_INVALID_XATTR = 0xffffffff [squashfs_fs.h:39]; xattr_id starts at it [inode.c:115].
- Only extended inodes carry the field: LREG [inode.c:226], LDIR [280], LSYMLINK (after skipping i_size target bytes with squashfs_read_metadata, then 4-byte xattr; read failure -> failed_read) [324-334], LBLKDEV/LCHRDEV [379], LFIFO/LSOCKET [421]. Basic types leave it at the sentinel.
- After the type switch: xattr_id != 0xffffffff AND msblk->xattr_id_table != NULL -> squashfs_xattr_lookup; error -> "Unable to read inode", iget fails; else i_blocks += ((xattr_size-1) >> 9) + 1 [inode.c:433-441]; otherwise xattr_count = 0 [443].
- Silent skip: a valid index in an image with xattr_id_table_start = -1 (or kernel without XATTR) gives no error and no xattrs. Index >= xattr_ids gives -EINVAL on inode read, so the lookup/readdir that fetches that inode fails.
- xattr_size == 0: `(0-1)>>9` in unsigned arithmetic gives a huge i_blocks; no guard (derived, unobserved).
- i_op: LREG, LBLKDEV/LCHRDEV, LFIFO/LSOCKET use squashfs_inode_ops [inode.c:228,380,422]; dirs squashfs_dir_inode_ops [258,283]; symlinks squashfs_symlink_inode_ops [315]; each has `.listxattr = squashfs_listxattr` [inode.c:453-455; linux:fs/squashfs/namei.c:229-232; linux:fs/squashfs/symlink.c:104-108]. Basic reg/dev/ipc inodes get no squashfs_inode_ops in the i_op greps (inode.c), and carry no xattr (unobserved beyond grep).

## check: xattr metadata layout read by listxattr and getxattr
Per-inode data are `count` entries starting at (xattr_table + BLK(ref)) : OFFSET(ref); BLK = (unsigned int)(ref >> 16), OFFSET = ref & 0xffff [squashfs_fs.h:200-202; linux:fs/squashfs/xattr.c:32-35,110-113]. xattr_table = header xattr_table_start (absolute offset of the first xattr metadata block) [xattr_id.c:72]. BLK is relative to xattr_table, i.e. the compressed-block offset within the xattr data area.
Entry: `struct squashfs_xattr_entry` {type __le16, size __le16, name[size]} (no NUL, no padding) then `struct squashfs_xattr_val` {vsize __le32, value[vsize]} [squashfs_fs.h:430-439]. Type bit 8 (VALUE_OOL=256): the inline value is an 8-byte __le64 reference (same BLK/OFFSET encoding) to the real val structure [xattr.c:148-164].
All reads use squashfs_read_metadata (metadata blocks, up to 8192 bytes, entries may span blocks via next_index): length<0 -> -EIO; offset <0 or >=8192 -> -EIO; block error -> that error; offset >= entry->length -> -EIO [linux:fs/squashfs/cache.c:437-481]. xattr.c does no bounds check of its own.

## check: prefix types and the handler table
- Types: USER=0, TRUSTED=1, SECURITY=2, VALUE_OOL=256, PREFIX_MASK=0xff [squashfs_fs.h:98-102].
- `squashfs_xattr_handler(type)`: any bit outside 0x1ff -> NULL ("ignore unrecognised type"); else switch(type & 0xff): 0 user, 1 trusted, 2 security, default (3..255) NULL [xattr.c:246-263]. Handlers: user ("user.") and security ("security.") have `.get` only; trusted ("trusted.") also `.list = capable(CAP_SYS_ADMIN)` [xattr.c:216-244]. Table squashfs_xattr_handlers = {user, trusted, security, NULL} installed as sb->s_xattr [xattr.c:265-270; super.c:361].
- No "system." (ACL) handler, no other prefix, no `.set`: xattrs are read only (VFS set error unobserved). Prefix strings are not stored on disk; only the suffix is.
- getxattr: VFS picks the handler by name prefix (outside squashfs, unobserved), calls `squashfs_xattr_handler_get` with handler->flags as name_index and the remainder as name [xattr.c:203-211].

## check: listxattr
`squashfs_listxattr` [xattr.c:26-102]:
1. xattr_id_table == NULL -> -EOPNOTSUPP, before the loop [39-41].
2. Loop xattr_count times (0 -> returns 0, empty list).
3. Read 4-byte entry header; error -> returned [50-53].
4. handler = squashfs_xattr_handler(type) (OOL bit allowed). If handler and (no .list or .list(d) true): output prefix+name+NUL. Trusted entries are listed only with CAP_SYS_ADMIN, else skipped silently [57,225-228].
5. With buffer: prefix_size+name_size+1 > rest -> -ERANGE [62-65]; copies prefix, reads name, NUL, advances [66-76]. rest -= prefix+name+1 [77]. With buffer NULL only the size is counted (name skipped via NULL read) [69-77].
6. Else (unknown type, extra bits, prefix 3..255, unprivileged trusted): skip name_size bytes [80-83].
7. Always skip the value: read 4-byte vsize header and skip vsize bytes [88-95]; for OOL entries this skips the 8-byte reference and never follows it.
8. Return buffer_size - rest [98]. Any -EIO aborts the whole call, no partial list.
No check of name_size against XATTR_NAME_MAX (255), none for embedded NUL.

## check: getxattr (squashfs_xattr_get)
[xattr.c:105-200]; name_index = handler->flags, name = remainder after prefix.
1. kmalloc(name_len) fails -> -ENOMEM [116-119].
2. Loop count entries [122]: read header [127-130]; prefix = type & 0xff (high bits including bit 8 are NOT rejected here, unlike listxattr) [133-134]; if prefix == name_index and name_size == name_len read the name into target, else skip it [136-143].
3. Match = equal prefix, equal length, strncmp equal [145-146]. On match: if type & VALUE_OOL read the 4-byte val header and the 8-byte reference, reposition to xattr_table + BLK(ref), OFFSET(ref) [148-164] (no check that vsize==8, no loop check); read val header (the real one) [166-171]; vsize = le32 into an `int`; if buffer: vsize > buffer_size -> -ERANGE [172-176], else read vsize bytes (errors propagate) [177-180]; with buffer NULL (size query) the value is not read; break [182].
4. No match: skip the val header and vsize bytes [186-193].
5. Return `count ? vsize : -ENODATA` [195]: a break leaves count non-zero; no match drains count to 0 -> -ENODATA. First match wins for duplicates.
6. Consequences: types with prefix byte 3..255 never match; a type such as 0x200 (prefix 0) matches user in getxattr but is ignored by listxattr (derived from the two code paths). No capable() test in get, so unprivileged get on trusted names is not refused by squashfs (VFS permission checks unobserved).

## check: xattr value sizes and name sizes
- name size u16, value size u32; no limit beyond read bounds and the caller's buffer [squashfs_fs.h:430-439].
- vsize is stored in an `int` [xattr.c:115,171]: >= 2^31 becomes negative; `vsize > buffer_size` compares against size_t (huge) so -ERANGE with a buffer, and with buffer NULL the negative value is returned (derived, unobserved).
- Id-table `size` is used only for i_blocks [inode.c:440]; `count` is the only loop bound. Fewer real entries than count run into following data or end in -EIO.

## check: errors from xattr failures (summary)
- xattr_ids == 0: -EINVAL, mount fails [xattr_id.c:79-80]
- index length != bytes_used - (start+16): -EINVAL, mount fails [xattr_id.c:92-93]
- index not increasing / gap > 8194 / last >= table_start / xattr_table_start >= table[0]: -EINVAL, mount fails [xattr_id.c:112-129]
- header or index unreadable: read error, mount fails [xattr_id.c:68-97]
- CONFIG off with table present: mount continues, xattrs ignored [xattr.h:29; super.c:377]
- inode index >= xattr_ids: -EINVAL on inode read [xattr_id.c:38]
- valid inode index, no xattr table: silently no xattrs [inode.c:433]
- listxattr without table: -EOPNOTSUPP [xattr.c:40]
- list/get buffer too small: -ERANGE [xattr.c:62-64,173-175]
- getxattr absent: -ENODATA [xattr.c:195]
- metadata read past data: -EIO [cache.c:446-459]
- unknown type: skipped in list, never matched in get (but high bits other than the prefix byte ignored in get)

## check: xattr id table placement (volume stubs)
- Kernel-enforced layout: [xattr data at xattr_table_start][id metadata blocks][16-byte header][index array], header+index ending exactly at bytes_used [xattr_id.c:89-93,119-129]. With a table present the id table's next_table bound is xattr_table_start [super.c:378]; with none it is bytes_used [super.c:364]. The id table (and export/fragment tables) therefore must lie before the xattr data. A writer that puts the id table after the xattr tables fails the id-table bound; that body is in the pilot's/other sections (not re-read here).
- The header field `unused` (offset 12) is ignored [xattr_id.c:72-73].


## option check 2026-12

Rules missing above, from a whole read of fs/squashfs/ (paths are `linux:fs/squashfs/`; code only, not observed).

- Mount option `errors=continue|panic`: panic fires only for failures inside `squashfs_read_data`, also during mount; structural -EINVAL refusals never panic [super.c:59-69,207; block.c:379-383].
- Mount option `threads=`: names need CONFIG_SQUASHFS_CHOICE_DECOMP_BY_MOUNT [super.c:72-89]; numbers need CONFIG_SQUASHFS_MOUNT_DECOMP_THREADS, 0 or more than 2*online CPUs is -EINVAL (not clamped), n>1 selects multi [super.c:91-125]. Remount changes `errors` only and forces read-only [super.c:496-508].
- `s_major`/`s_minor` are compared as signed short: s_minor 0x8000..0xFFFF passes (mounts); s_major 0x8000..0xFFFF reports "older" [super.c:154,158-167].
- Mount check order: superblock read, magic, version, compressor, bytes_used, block_size > 1 MiB, PAGE_SIZE > block_size, block_log > 20, block_size != 1<<block_log, root offset > 8192, caches, compressor options and decompressor, xattr id table, id table, lookup table, fragment table, directory_table > next_table, inode_table >= directory_table, root inode [super.c:190-465].
- LZ4 needs the options block: flags bit 10 clear gives -EIO at mount [decompressor.c:119; lz4_wrapper.c:37-39]. gzip, lzo and zstd never look at the options content or length.
- Directory header `count` 0xFFFFFFFF wraps to 0 entries and passes the > 256 check in readdir and lookup [dir.c:162-167; namei.c:163-168].
- Entry `type` > 7 fails readdir only; lookup does not read it [dir.c:197-198; namei.c:189-227].
- getxattr matches an entry on the low type byte only, listxattr skips a type with unknown bits: an entry can be gettable but unlisted [xattr.c:53,137-142,246-262].
