# Trace: linux v7.3 fs/udf, area directory and ea (reader)

Source `linux` v7.3, path `fs/udf/`. Pointers are `linux:fs/udf/<file>:<line> <symbol>`. Offsets are computed from the packed structs in `ecma_167.h`; they match ECMA-167 4/14 and are derived. Outcomes are for `mount -t udf -o ro` unless said otherwise. `-EFSCORRUPTED` from a directory read is an error on `readdir` or `lookup`; the mount survives. The errno user space sees is `unobserved`.

Layouts: FID = tag 0-15, fileVersionNum 16 (le16), fileCharacteristics 18, lengthFileIdent 19, icb (long_ad, 16 bytes: extLength 20, extLocation block 24 + partition 28, impUse 30) 20-35, lengthOfImpUse 36 (le16); fixed size 38; then impUse, fileIdent, padding. linux:fs/udf/ecma_167.h:467-477 struct fileIdentDesc. Entry length = ALIGN(38 + lengthOfImpUse + lengthFileIdent, 4). linux:fs/udf/udfdecl.h:131-136 udf_dir_entry_len. Characteristics bits: 0x01 hidden, 0x02 directory, 0x04 deleted, 0x08 parent, 0x10 metadata. ecma_167.h:480-484.

## check: FID verification (udf_verify_fi)
Run on every FID the iterator reads (readdir, lookup, get_parent, add/delete). Any failure: `-EFSCORRUPTED` with `udf_err`; the iteration stops and the error goes to the caller. linux:fs/udf/directory.c:19-65 udf_verify_fi.
- tagIdent (tag offset 0) != 257 (TAG_IDENT_FID): `-EFSCORRUPTED`. directory.c:23-29
- lengthOfImpUse (FID offset 36) & 3 != 0: `-EFSCORRUPTED`. directory.c:31-36
- padded entry length > block size: `-EFSCORRUPTED` (the spec allows a long impUse; Linux does not). directory.c:37-47
- pos + entry length > directory i_size (informationLength): `-EFSCORRUPTED`. directory.c:48-53
- entry length != 16 + descCRCLength (tag offset 10): `-EFSCORRUPTED`. directory.c:54-63
- NOT checked: tag checksum (byte 4), descCRC (tag offset 8), tagLocation (tag offset 12), descVersion, tagSerialNum, fileVersionNum, the FID icb extLength. The FID is copied from the buffer, not read through `udf_read_tagged`. directory.c:67-122 udf_copy_fi. A FID with bad checksum, bad CRC or wrong tagLocation is read normally.

## check: FID copy and EOF handling (udf_copy_fi)
- pos >= i_size: no copy, `name = NULL`, success (EOF). directory.c:74-78
- i_size < pos + 38 (fixed part runs past the end): `-EFSCORRUPTED` "entry straddling EOF". directory.c:79-84. Trailing bytes under 38 at the end of a directory fail when the iterator reaches them.
- Allocation type in-ICB (flags & 7 == 3): FIDs read from `i_data + lenEAttr + pos`; name at +38+lengthOfImpUse. directory.c:85-95
- Block-based: when `off + 38 > blocksize` the fixed part is joined from bh[0] and bh[1]; the name is taken from bh[0], bh[1] or `namebuf` (255 bytes) when it straddles. directory.c:97-120

## check: directory extent walk (udf_fiiter_init, advance, load_bhs, advance_blk)
- In-ICB directory: no extent walk. directory.c:264-267
- Otherwise `inode_bmap(pos >> blkbits)`: result <= 0 or extent type != recorded-allocated (type 0): if pos == i_size the iterator is at EOF (returns 0); else `-EFSCORRUPTED` "position not allocated". directory.c:269-279
- So an extent of type 1 (allocated, not recorded), 2 (not allocated) inside i_size: `-EFSCORRUPTED`. directory.c:271, :181
- `udf_fiiter_advance_blk`: next block of the extent; at the extent end `udf_next_aext`; AD error: that error; no AD or extent not recorded: pos == i_size gives EOF, else `-EFSCORRUPTED` "extent after position not allocated". directory.c:167-192
- `udf_fiiter_load_bhs`: read failure `-EIO`, no buffer `-ENOMEM`; also loads the next block when the fixed part straddles or `off + entry length > blksize`; a missing next extent is then `-EFSCORRUPTED` (unless pos == i_size). directory.c:194-242
- Extents longer than i_size: scanning stops at i_size; the rest is ignored. namei.c:66-68, dir.c:77-79
- i_size beyond the allocated extents: `-EFSCORRUPTED` when the iterator reaches the unallocated block.
- AD kinds: short and long via `udf_next_aext`; ext_ad is refused at inode read (area file).

## check: readdir (udf_readdir)
- ctx->pos 0: emits "." (synthetic), pos 1. dir.c:47-51
- Position = `(byte offset >> 2) + 1`. dir.c:52, :89
- Skipped silently: DELETED (0x04) unless mount option `undelete`; HIDDEN (0x01) unless mount option `unhide`. dir.c:91-99; udf_sb.h:24-25; super.c:545-548
- PARENT (0x08): emits ".." through `dir_emit_dotdot`, the FID's icb is not used; continues. dir.c:101-105. A PARENT FID that is also deleted or hidden is skipped by the earlier branches. dir.c:91-99
- Otherwise the name is decoded with `udf_get_filename(..., lengthFileIdent, 254)`; a negative result (lengthFileIdent 0 gives -EIO, bad compression id, odd length, empty result -EINVAL) skips that entry only, no error. dir.c:107-110; unicode.c:376-392
- Inode number = `udf_get_lb_pblock` of icb extLocation, offset 0; type DT_UNKNOWN. dir.c:112-114. Not checked here whether the icb is valid (`unobserved`: result for an out-of-range partition; area partition).
- FID bits DIRECTORY (0x02) and METADATA (0x10) are not read by readdir or lookup; the type comes from the target ICB fileType.
- Iterator error: returned after the entries already emitted. dir.c:77-79, :129. No resync after a corrupt FID. directory.c:290-318
- Changed directory (iversion) restarts the scan from 0. dir.c:64-69; not relevant for a static image.

## check: lookup (udf_lookup, udf_fiiter_find_entry)
- Name length > 254: `-ENAMETOOLONG`. namei.c:114-115
- Scan 0..i_size; skip DELETED unless `undelete`, HIDDEN unless `unhide`. namei.c:66-77
- PARENT entry and lookup name ".." matches (used by `udf_get_parent` for export). namei.c:79-81, :915-928
- `lengthFileIdent == 0`: skipped. namei.c:83-84
- Compare: decoded (translate) name equals the lookup name, same length, byte for byte; no case folding. namei.c:31-38, :86-93
- A decode error on any scanned entry aborts the whole lookup with that errno (`-EINVAL`, `-EIO`), unlike readdir, which skips it; entries after it are unreachable by lookup. namei.c:86-91
- Found: icb extLocation goes to `udf_iget`; the icb extLength and the uniqueID in impUse are not used. namei.c:121-128. Duplicate names: the first non-skipped wins.
- Errno of a failing `udf_iget` through `d_splice_alias`: `unobserved`. namei.c:127-130

## check: FID target inode
- fileType comes from the target ICB, not FID bit 0x02. FID says directory, ICB says regular: regular file. inode.c:1606-1621 udf_read_inode
- Types: 4 directory; 5, 0, 249 (realtime), 248 (VAT20): regular; 6 block, 7 char (need EA type 12 subtype 1, else `-EIO`); 9 FIFO; 10 socket; 12 symlink; 250, 251, 252 metadata files; others (including 13 stream directory, 11 terminal entry, 3 indirect entry, 1 USE, 8 stream): `-EIO` "unknown file type". inode.c:1606-1664
- fileLinkCount 0 on a non-hidden inode: `-ESTALE`. inode.c:1525-1532
- uid/gid 0xFFFFFFFF is replaced by the mount's value. inode.c:1499-1510

## check: name decoding, CS0 to output (udf_name_from_CS0, translate=1)
Used for FID identifiers and symlink components. unicode.c:148-270.
- `slen == 0`: `-EIO` (before decoding). unicode.c:381-382. Result 0: `-EINVAL`. unicode.c:389
- First byte: 8 = 1-byte chars; 16 = 2-byte big-endian chars; anything else (including 254, 255): `-EINVAL`. unicode.c:182-188
- Remaining length (after the id byte) not a multiple of the char width: `-EINVAL`. unicode.c:193-196
- Extension: last '.' among the final 5 characters with at least one char after it (`ext_i_len > 0`); kept separately, up to EXT_SIZE 5. unicode.c:198-226; constants :36-41
- Illegal: U+0000, '/', value > U+10FFFF, bad surrogates; with an iocharset also > MAX_WCHAR_T. Replaced by '_' (a run collapses to one '_' in translate mode); needsCRC set. unicode.c:43-84, :87-146, :108-110
- A char the iocharset cannot convert: '_' and needsCRC. unicode.c:140-143
- Too long (output limit 254): cut where name + 5-char CRC + extension still fit (`o_crc`); needsCRC. unicode.c:99-103, :231-243, :250-262
- Name that is "." or "..": needsCRC. unicode.c:247-249
- needsCRC: truncated name + '#' + 4 uppercase hex digits of crc_itu_t(0, ocu, ocu_len) over the characters after the compression id byte, then the extension (cut to `ext_crc_len`). unicode.c:190-191, :250-262
- 16-bit chars are big-endian. unicode.c:50-52. A high surrogate (D800-DBFF) followed by a low (DC00-DFFF) makes one code point; a lone high at the end, a low in the high position, or a high not followed by a low is illegal: '_' + CRC. unicode.c:53-80
- Trailing spaces and periods are not altered (no rule in the code). Both 8-bit and 16-bit names are accepted whatever the volume revision.
- Mount options: default or `iocharset=utf8` or `utf8`: `s_nls_map` NULL, UTF-8 output via `utf32_to_utf8`. `iocharset=<name>`: NLS table loaded (unknown name: option error "iocharset not found"), output via `uni2char`. super.c:619-640; unicode.c:177-180, :124-133. Unrepresentable chars: '_' with CRC.

## check: name encoding (udf_name_to_CS0), writing only
Not on the read path. 8-bit when every char <= 0xFF, else 16-bit; chars above U+FFFF as surrogate pairs; invalid UTF-8 becomes '?'; result longer than 255 bytes: 0 (`-ENAMETOOLONG`). unicode.c:272-349; namei.c:230-236.

## check: symlink path components (udf_pc_to_char)
Data (informationLength bytes) is a sequence of PathComponents: componentType 0, lengthComponentIdent 1, componentFileVersionNum 2-3, componentIdent from 4. symlink.c:28-100; ecma_167.h:779-784.
- i_size > blocksize: `-ENAMETOOLONG`. symlink.c:111-115
- In-ICB: read from `i_data + lenEAttr`; else block 0 via `udf_bread`; no block: `-EFSCORRUPTED` or the read error. symlink.c:117-127
- Fewer than 4 bytes left for a header: `-EIO`. symlink.c:39-40
- Type 1 with lengthComponentIdent > 0: the identifier is skipped, nothing output; with length 0 it acts as type 2. symlink.c:44-53. The skip is not bounds-checked (`unobserved`: effect on a following header).
- Type 2: output restarts (`p = to`) with '/'; buffer full: `-ENAMETOOLONG`. symlink.c:54-60
- Type 3: "../"; type 4: "./"; both ignore the identifier length (no advance); `-ENAMETOOLONG` if the buffer is too small. symlink.c:61-75
- Type 5: `elen += length`, `elen > fromlen`: `-EIO`; name decoded by `udf_get_filename` (translate), its error is returned; then '/' appended, `-ENAMETOOLONG` if full. symlink.c:76-92
- Types 0 and 6+: no case; header consumed, nothing output, identifier bytes not skipped (parsed as the next header). symlink.c:43-93
- End: the last '/' becomes NUL (when more than the first char was written), else NUL at the start. symlink.c:95-98
- `stat` size = strlen of the converted string. symlink.c:136-161. Output buffer PAGE_SIZE. symlink.c:129
- File type 12 gives i_mode 0777. inode.c:1634-1639. Loop depth is VFS: `unobserved`.

## check: extended attribute header and EA space (udf_get_extendedattr)
Linux reads EAs on the read path only for char and block special files (type 12, subtype 1, DeviceSpecification), from the EA area at the start of `i_data` (after the 176-byte FE or 216-byte EFE). inode.c:1654-1664; misc.c:128-176. Callers: inode.c:1656 (read), :1818 (write).
- File types 6 and 7: lookup NULL gives `-EIO` for that inode. inode.c:1662-1663
- `lengthExtendedAttr == 0`: NULL. misc.c:138
- EAHD (24 bytes: tag 0-15, impAttrLocation 16, appAttrLocation 20): tagIdent must be 262 and tagLocation must equal the inode's logical block number, else NULL. EAHD checksum and CRC are not verified. misc.c:142-147; ecma_167.h:623-627
- Scan start: type < 2048: offset 24; 2048 <= type < 65536: impAttrLocation; else appAttrLocation. Type 12 uses offset 24. misc.c:149-154
- Loop `while (offset + 12 < lengthEAttr)`; generic header 12 bytes: attrType le32 +0, attrSubtype +4, reserved +5..7, attrLength le32 +8. misc.c:156-160; ecma_167.h:630-636
- attrLength < 12 or > lengthEAttr - offset: loop ends, NULL. misc.c:162-165
- Match: attrType and attrSubtype equal; else `offset += attrLength`. misc.c:167-171
- deviceSpec: impUseLength +12, major +16, minor +20; attrLength is not checked to cover them. inode.c:1654-1660; ecma_167.h:689-698. `unobserved`: result for attrLength 12.
- Bounds: lengthExtendedAttr > blocksize: `-EIO`; alloc offset + lengthAllocDescs > blocksize: `-EIO`. inode.c:1588-1592. No check of multiple of 4.
- The FE extendedAttrICB (offset 112) is never followed.
- All other EA types are ignored by readers; they only shift the allocation descriptors via lengthExtendedAttr. Uid, gid and permissions come from the FE, not from EAs.

## check: stream directory handling
- EFE only: `streamDirectoryICB` (EFE offset 152): `i_streamdir = (extLength != 0)`, location stored; `objectSize` (EFE offset 64) minus informationLength gives `i_lenStreams` (0 when smaller). inode.c:1573-1580. FE: `i_streamdir = 0`. inode.c:1553
- The stream directory is never opened or listed on the read path; it is only written back. inode.c:1875-1879. Named streams are invisible.
- A FID pointing at a type 13 ICB: `-EIO` unknown file type. inode.c:1649-1652
- FSD streamDirectoryICB: not read (area file).

## check: parent FID and ".."
- readdir emits ".." only for a PARENT FID; the FID's name and icb are not decoded, `dir_emit_dotdot` takes the inode from the VFS dentry parent. dir.c:101-105
- Only `udf_get_parent` follows its icb. namei.c:915-928
- No PARENT FID: readdir lists "." (dir.c:47-51) and no ".."; `get_parent` returns -ENOENT. dir.c:101-105, namei.c:96-97
- A PARENT bit on a non-first FID is handled the same. dir.c:101

## check: iteration edge cases
- Last entry ends exactly at i_size: loop ends, success. dir.c:118-121
- Minimum entry length 40 (ALIGN(38,4)); an entry cannot be 0 long.
- A FID straddling into an unallocated block: `-EFSCORRUPTED`. directory.c:181-190
- i_size 0: no FIDs are read; readdir emits "." only, no "..". dir.c:47-55
- Example: 2048-byte block, name 255 bytes, impUse 0: 38+255 = 293, padded 296.

## unobserved (summary)
- Errno user space sees for `-EFSCORRUPTED` and `-EIO` on readdir and lookup; Type 1 component skip beyond the buffer; `udf_get_lb_pblock` on an out-of-range partition in readdir; deviceSpec shorter than 24 bytes.
