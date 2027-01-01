# Trace: linux v7.3 fs/udf as writer, area file data and allocation

Source `linux` v7.3, `fs/udf/` (pointers `file:line symbol`); older tags named where used (only v2.6.12, v5.0, v5.17, v7.2, v7.3 have `fs/udf` in the cache). Companion reader trace: linux-file.md. Everything here is read from code, not observed; "unobserved" marks what the code cannot settle. Offsets are descriptor offsets; L_EA = lengthExtendedAttr, L_AD = lengthAllocDescs, bs = block size, A = fixed part (FE 176, EFE 216, USE 40).

## Which entry: FE or EFE, revision, strategy (udf_new_inode)
- EFE iff UDF_FLAG_USE_EXTENDED_FE, set when LVID minUDFReadRev >= 0x0200 (super.c:2280-2281). ialloc.c:48-59. Otherwise FE. mkudffs 2.01 default: read and write rev 0x0201, so EFE (udftools defaults.c:298-299); `--udfrev=0x0150` gives FE.
- `s_udfrev` = minUDFWriteRev (super.c:2278). Creating an EFE raises it to at least 0x0200 (ialloc.c:50-52); close writes it back to minUDFRead/WriteRev if larger (super.c:2130-2133).
- Writer supports up to 0x0201 (udf_sb.h:14); 2.50/2.60 volumes are not written.
- An existing inode keeps its type (FE stays FE, `i_efe` from the read), even on a 2.00+ volume.
- Strategy: new inodes are strategy 4 (`i_strat4096 = 0`, super.c:162): strategyType 4, numEntries 1, strategyParameter 0. A rewritten strategy-4096 inode gets 4096, parameter 1, numEntries 2; the indirect entry at block+1 is not written (inode.c:1908-1915).
- New inode block: `udf_new_block(goal = parent directory's ICB block, parent's partition)` (ialloc.c:66-69). Not counted in logicalBlocksRecorded.

## udf_new_inode: in-memory defaults (ialloc.c:40-112)
- uniqueID = current LVHD uniqueID, then incremented; low 32 bits wrapping to 0 adds 16 (super.c:2145-2170). No LVID: 0. mkudffs image with counter 16: first files get 16, 17, 18... `i_generation` = same.
- uid/gid: `inode_init_owner` (caller fsuid; gid from caller or setgid parent), replaced by `uid=N`/`gid=N` if given (ialloc.c:79-83). Mode is what VFS passes (process umask already applied); the `umask=`, `mode=`, `dmode=` options are not applied at creation.
- L_EA 0, L_AD 0, checkpoint 1, extraPerms = U_CHATTR plus delete bits (below), atime = mtime = ctime = now, createTime = mtime (ialloc.c:90-103).
- alloc type: `adinicb` (default) gives in-ICB (3); else `shortad` gives short (0); else long (1). ialloc.c:97-102. Applies to files, directories, symlinks, device and FIFO/socket nodes.

## Mount options as written: noadinicb, adinicb, shortad, longad
- Default flags ADINICB and STRICT (super.c:255); SHORT_AD clear, so long. `noadinicb` clears ADINICB (super.c:552); `shortad` sets, `longad` clears SHORT_AD (super.c:557-561). Last one wins.
- The revision does not influence the AD type. mkudffs `--ad` affects only entries mkudffs wrote.
- extended_ad (type 2) is never written.
- A file's AD type is fixed once it leaves the ICB; no path returns an extent file to in-ICB (truncate to 0 keeps short/long with L_AD 0).

## Mount options as written: uid=, gid=, forget, umask=, mode=, dmode=
- On write: uid = 0xFFFFFFFF if `uid=forget`, else the inode's uid; gid likewise (inode.c:1787-1795).
- On read, uid 0xFFFFFFFF or `uid=N` set gives `s_uid` (N, or overflowuid 65534 without the option) (inode.c:1498-1503, super.c:261). So a rewrite of an entry with uid -1 stores 65534 without `uid=`, and `uid=N` rewrites every dirtied entry to N.
- `mode=`/`dmode=` replace the read mode, then `umask` clears bits (inode.c:1512-1520); the next udf_write_inode stores that masked mode. setuid/setgid/sticky taken from icbTag are lost when `mode=`/`dmode=` applies.
- chown to another id under `uid=N`/`gid=N`: EPERM (file.c:226-233).

## Permissions, icbTag flags, chmod (UDF-VAL-ICB-013, PERM)
- permissions = o bits (mode&7) | (mode&070)<<2 | (mode&0700)<<4 | extraPerms (inode.c:1797-1802). Delete bits track write: owner w adds 0x4000, group w 0x200, other w 0x10 (inode.c:1699-1714); new files also have U_CHATTR 0x2000. chmod refreshes the delete bits (file.c:244-245).
- Worked: 0644 file = 0x7884; 0755 directory = 0x7CA5; symlink 0777 = 0x7EF7. Creation mode 0644/0755 assumes umask 022 (process choice).
- icbTag.flags (tag offset 34) = alloc type | SETUID 0x40 | SETGID 0x80 | STICKY 0x100 from the mode (inode.c:1934-1942). Every other flag bit is 0 after a rewrite (the block is zeroed first), including bits another writer had set.

## udf_write_inode: the whole entry (inode.c:1748-1964)
The block is `memset` to 0 (inode.c:1769), then:
| field (FE / EFE offset) | value |
|---|---|
| uid 36, gid 40, permissions 44 | above |
| fileLinkCount 48 | directory: i_nlink - 1; hidden inode: 0; else i_nlink (inode.c:1804-1811) |
| recordFormat, displayAttr, recordLength 50-55 | 0 |
| informationLength 56 | i_size |
| objectSize EFE 64 | i_size + lenStreams (new files: i_size) (inode.c:1871) |
| logicalBlocksRecorded FE 64 / EFE 72 | 0 if in-ICB; else i_blocks rounded up to blocks (inode.c:1840-1845) |
| access 72/80, modification 84/92, attr 96/116, create EFE 104 | from inode (below) |
| checkpoint 108/128 | stored value (new: 1; existing: preserved) |
| extendedAttrICB 112/136 | 0 (an external EA ICB of another writer is dropped) |
| streamDirectoryICB EFE 152 | only if the entry had one: its location, extLength = bs (inode.c:1875-1882); else 0 |
| impIdent 128/168 | "*Linux UDFFS" (osta_udf.h:58), suffix[0]=4, [1]=5 |
| uniqueID 160/200 | i_unique |
| L_EA 168/208, L_AD 172/212 | stored |
| from A | `i_data` (bs - A bytes): EAs, then in-ICB data or ADs |
| tag | ident 261/266 (263 for USE, then only L_AD and i_data), version 3 if s_udfrev >= 0x0200 else 2, serial = FSD tag serial (super.c:850), location = ICB block, descCRCLength = A + L_EA + L_AD - 16, CRC, checksum (inode.c:1943-1954) |

- fileType (offset 27): USE 1, directory 4, regular 5, block 6, char 7, FIFO 9, socket 10, symlink 12 (inode.c:1917-1932). Types 0 (undefined) and realtime are read as regular and rewritten as 5.
- priorRecordedNumDirectEntries, parentICBLocation: 0.
- Bytes after A + L_EA + L_AD are whatever `i_data` holds: zero for entries Linux built (removed ADs are overwritten with zero, in-ICB shrink zeroes the tail); bytes of an entry read from another writer are carried over. No zero-length terminator AD is added; the list ends at L_AD (UDF-VAL-EXTENT-012).
- Written at inode writeback, not synchronously at the operation (except IS_SYNC). The file data in ICB is copied from the page cache into i_data at writeback (inode.c:184-203).

## Timestamps (udftime.c:63-87)
- Format: typeAndTimezone = 0x1000 | (tz offset minutes & 0x0FFF); offset = -sys_tz.tz_minuteswest (a UTC build VM gives 0x1000). year, month, day, hour, minute, second, centiseconds, hundredsOfMicroseconds, microseconds: resolution 1 us (`s_time_gran` 1000, super.c:2215).
- atime, mtime, ctime from the inode (VFS: relatime, write and truncate set mtime and ctime). attrTime = ctime.
- EFE createTime = creation mtime, lowered to the minimum of atime/mtime/ctime at each write (inode.c:1740-1746, :1884-1892). FE has none and no EA is written for it.
- v2.6.12 (UDF-VAL-TIME-004): pre-1970 times are truncated toward zero: 1969-12-31 23:59:59 UTC gives year 1970-01-01, second byte 0xFF (udftime.c:137-143, C division of -1).

## In-ICB data: threshold and limits
Stays in ICB iff `position + count <= bs - (A + L_EA)` (file.c:102-110, strict `<` triggers expansion; truncate-grow inode.c:1293-1299 is the same). Exactly at the limit stays in ICB (UDF-VAL-EXTENT-005: decided by code). L_AD = informationLength (file.c:116), logicalBlocksRecorded 0.
| bs | FE max (L_EA 0) | EFE max |
|---|---|---|
| 512 | 336 | 296 |
| 2048 | 1872 | 1832 |
| 4096 | 3920 | 3880 |
UDF-VAL-EXTENT-004: 100 bytes gives L_AD 100 = informationLength, data at A + L_EA. In-ICB shrink: bytes past the new size zeroed, L_AD = new size (inode.c:1310-1319).

## Conversion to blocks (udf_expand_file_adinicb, inode.c:402-465)
- L_AD 0 (empty file): only the type flips to short or long (by SHORT_AD, whatever `adinicb` says); no block allocated.
- Otherwise: data copied to the page cache, AD area zeroed, L_AD 0, type set, block 0 allocated with normal file allocation (preallocation included), data written there. L_EA kept. Failure restores in-ICB.
- Directories convert in namei.c:133-195 (one AD of length i_size, tags of the FIDs rewritten; no preallocation). Symlinks with `noadinicb` get one block of bs, then trimmed to i_size (namei.c:604-642, :715).

## Allocation and first block choice
- Goal: previous allocation + 1 for a sequential writer (`i_next_alloc_goal`), else the end of the preceding extent, else ICB block + 1 (inode.c:902-907).
- Bitmap: goal if free; else scan the next 64 bits, then the first fully free byte or set bit, walking back up to 7 bits (balloc.c:239-326). Data contiguity of a fresh image is likely but a property of the free map (unobserved).
- AD partition reference = the inode's partition (long_ad); short_ad has none. long_ad impUse 6 bytes zero (inode.c:2183-2187): no flags, no unique ID (UDF-VAL-EXTENT-006, AD-029: Linux writes zero).

## Extents: split, merge, maximum length (inode.c:732-1199)
- Recorded extent with non-block length is rounded up when a write lands in it (inode.c:816-830) or when the file is extended past it (inode.c:536-544).
- Write into a type 2 or type 1 extent: split into before / written block (type 0) / after. A type 1 part before the written block is freed and becomes type 2 (inode.c:982-992).
- Merge (only within the 3-5 ADs around the write, EXTENT_MERGE_SIZE 5): same type and physically contiguous (type 2: always), if len1 + len2 + bs - 1 <= 0x3FFFFFFF. Largest merged data extent: 2^30 - bs (512: 1073741312; 2048: 1073739776; 4096: 1073737728).
- Also in merge: a type 1 extent followed by anything else (not merged) is freed and becomes type 2 (inode.c:1150-1197). The last entry of the window is never converted.
- Result: Linux does not leave a type 1 extent inside a file; its only type 1 extents are the trailing preallocation (UDF-VAL-EXTENT-006, AD-023: the hypothesis "a further write past the preallocation" does not leave one, because `udf_map_block` discards preallocation for a block at or past the extent total, inode.c:389-390).

## Preallocation and release
- Regular files only (directories and symlinks: none, inode.c:498-499). After allocating a block at the end of the list: up to UDF_DEFAULT_PREALLOC_BLOCKS = 8 following free blocks become one type 1 extent (inode.c:1021-1115, balloc.c:175-221).
- Released when the last writer closes (file.c:175-191): `udf_discard_prealloc` removes a last extent of type 1 and frees it, then `udf_truncate_tail_extent` sets the last extent's length to exactly informationLength (not rounded) (truncate.c:63-170). After a normal write and close: one type 0 short_ad/long_ad with extLength = informationLength (UDF-VAL-EXTENT-001: 512 at bs 512).
- The early return `ALIGN(i_size) == ALIGN(lenExtents)` (truncate.c:136-138) means nothing is discarded if they agree.
- A FE written while a writer is still open (sync, then snapshot or power cut) contains the type 1 tail. Linux has no other way to leave one.
- Derived, unobserved: if a file has a trailing hole of at most 8 blocks and its start is written (truncate then write), the preallocation can swallow the whole hole, and the close then removes it, leaving extents shorter than informationLength. Write first and truncate afterwards (as UDF-VAL-EXTENT-006 does) to avoid this.

## Holes and extension (truncate-grow, write past EOF)
- No `fallocate` method (file.c:201-213): VFS returns EOPNOTSUPP. mmap writes allocate like write (file.c:40-80).
- Hole extents: type 2 with location 0, partition 0 (also for long_ad). Length is in bytes, not rounded, so the last hole extent may be partial (inode.c:590-615). Each at most 2^30 - bs; a preceding type 2 extent is filled up first (inode.c:547-556).
- truncate -s N larger: in-ICB with N fitting keeps in-ICB; else expand, then (udf_extend_file, inode.c:656-730): if N lies in the last extent's block, that extent is lengthened to N, keeping its type (inode.c:634-654); else the last extent is rounded up to bs and type 2 extents appended. Blocks: none allocated.
- Write past EOF: preallocation discarded if the block is at or past the extent total; then hole extent(s), then the data extent. UDF-VAL-EXTENT-006 (write, close, write at 4*bs): type 0 (bs), type 2 (3*bs), type 0 (bs). In the same open the second write lands in the type 1 tail, whose earlier blocks are freed and become type 2: the layout is also a hole (only the data block differs).
- UDF-VAL-EXTENT-006 second route: truncate -s 4096 on an empty file, bs 512, `shortad`: one type 2 short_ad, extLength 4096, position 0 (correct).
- UDF-VAL-EXTENT-013: 5 GiB at bs 2048 = five extents of 0x3FFFF800 + one of 10240 (0x2800): six type 2 ADs.
- UDF-VAL-EXTENT-006: the appended hole AD's extPosition is written 0.
- UDF-DMG-FILE-012 (v5.2 route, "extents sum to 100, informationLength 150"): v5.2 is not in the cache (unobserved). v7.3 lengthens the extent to 150, so it does not produce that state.

## Shrink and delete (udf_setsize, udf_truncate_extents)
- Tail block zeroed (`block_truncate_page`), then the extent holding the new size is cut to the exact byte length (a type 1 one becomes type 2 and is freed), later extents are zeroed and their blocks freed; a cut on a block-0-of-extent boundary removes that AD (inode.c:1321-1335, truncate.c:25-57, :197-292). AEDs that empty are freed; one that keeps ADs gets a new L_AD. mtime and ctime set.
- UDF-VAL-EXTENT-019 writer route: i_size is set (inode.c:1325) before the extents are trimmed, but no descriptor write is made between the two steps; a FE with the intermediate state exists only if writeback races there. A VM stop cannot be aimed at it reliably (the field edit is the route).
- Delete: evict truncates to 0, writes the entry (link count 0, size 0, L_AD 0 for extent files) and frees its block (inode.c:134-164); the freed block still holds that entry.

## Allocation extent descriptors (type 3)
- Trigger: adding an AD when `offset + 2*adsize > bs` (inode.c:2142-2155). Slots in the entry: n = floor((bs - A - L_EA)/adsize). Adding the n-th extent puts a type 3 AD in slot n and the extent in the new block: the entry holds n-1 data ADs. An AED with m = floor((bs-24)/adsize) slots holds m-1 data ADs before the next.
| bs | n FE short/long | n EFE short/long | m short/long |
|---|---|---|---|
| 512 | 42 / 21 | 37 / 18 | 61 / 30 |
| 2048 | 234 / 117 | 229 / 114 | 253 / 126 |
| 4096 | 490 / 245 | 485 / 242 | 509 / 254 |
- An AED exists for a file with at least n data extents. So at 2048 FE short: 234 extents already need it (UDF-VAL-EXTENT-007/034 "more than 234" is sufficient). UDF-VAL-EXTENT-007 (EFE 512, 38 extents: 36 + type 3 in the entry, 2 in the AED), AD-010 (97th extent opens the second AED) and AD-017 (228 data + type 3, never 229 data in the entry) agree with the code.
- Preallocation counts while open: it can force an AED that close removes (delete_aext frees an AED that would be left empty and zeroes the type 3 AD, L_AD -= 2*adsize, inode.c:2402-2421).
- Pointer: extLength = 0xC0000000 | bs; position = new block in the same partition; long_ad impUse 0.
- AED block: zeroed, tag ident 258, version 3 if s_udfrev >= 0x0200 else 2, tagSerialNum 1 (not the FSD serial), tagLocation = the block, previousAllocExtLocation = block of the preceding entry/AED only with `nostrict`, 0 with the default `strict`; L_AD counts its ADs including its own type 3 (inode.c:1996-2073).
- AED CRC length: with `nostrict` or s_udfrev >= 0x0201: 8 + L_AD (tag 16 bytes; whole header plus ADs). With strict and s_udfrev < 0x0201: header only, 8 (inode.c:2112-2118, :2195-2202, truncate.c:185-188).
- AED allocation passes no inode (inode.c:2146), so it is not counted in logicalBlocksRecorded. Derived, unobserved: when `udf_delete_aext` empties and frees an AED (inode.c:2415, inode passed) the count is decremented for a block never added, leaving logicalBlocksRecorded one block low (preallocation-discard case).

## logicalBlocksRecorded
Data blocks allocated through the inode (including preallocation while held, directory blocks, excluding holes, the ICB block and AED blocks), rounded up to blocks; 0 for in-ICB.

## Link count, directory entries (create, mkdir, link, unlink)
- File 1; `ln` increments. Directory: mkdir stores 1 (i_nlink 2), each subdirectory adds 1 to the parent's (namei.c:444, :469; write subtracts 1). Symlink 1.
- New FID: fileVersionNum 1, L_IU 0, ICB long_ad length = bs, location = child entry, impUse[2..5] = child uniqueID low 32 bits (namei.c:302-304, :359-362). Hard link: the second FID gets a freshly consumed uniqueID, not the file's (namei.c:741-746). Tag version 3 if s_udfrev >= 0x0200 else 2 (namei.c:296-301).
- unlink: FID gets the DELETED bit; with `strict` (default) its icb is zeroed, with `nostrict` kept (namei.c:321-328). LVID numFiles/numDirs adjusted (namei.c:331-344).
- UDF-VAL-LVID-007: 4 creations from counter 16 give 16..19, LVHD 20. UDF-VAL-LVID-007: confirmed by super.c:2162-2165.

## LVID while writing (LVID-002, UDF-VAL-LVID-002)
- Mount rw: integrityType CLOSE -> OPEN (else INCONSISTENT kept), impl identSuffix 4/5, recordingDateAndTime, CRC, synced (super.c:2081-2109). A snapshot before umount has integrityType 0.
- Close: maxUDFWriteRev raised to 0x0201, min revs raised to s_udfrev, integrityType CLOSE unless inconsistent (super.c:2111-2143).

## Device nodes and EAs (EA cases, udf_add_extendedattr)
- mknod b/c stores EA type 12 subtype 1 (inode.c:1815-1838, misc.c:34-126): EAHD (24 bytes: version per s_udfrev, FSD serial, both attribute locations 0xFFFFFFFF, CRC over 8 bytes) then deviceSpec of **56** bytes: header 24 (attrLength 56, impUseLength 32) + regid "*Linux UDFFS" (suffix 4,5) as impUse, major, minor. **L_EA = 80.** L_AD 0; type stays in-ICB (default) or short/long.
- Only for device nodes does Linux create EAs; existing EAs are carried through rewrites unchanged.
- UDF-VAL-EA-006/014/015/016/017 say L_EA = 48 and attrLength 24: this code gives L_EA 80, attrLength 56 (UDF-VAL-EA-011 agrees). Their offsets need checking.

## Symlinks (SYMLINK cases)
- Data = path components: leading slash(es) type 1 (L_CI 0), `..` 3, `.` 4, names 5 with CS0 identifier; componentFileVersionNum 0; informationLength = total (namei.c:646-713). Mode 0777, fileType 12.
- In-ICB by default: limit is bs - (A + L_EA) = the same as data. With `noadinicb`: one block, extent length trimmed to informationLength.

## Older kernels
- UDF-DMG-EXTENT-016, v2.6.12: truncate-grow writes `type 2 | byte count` with no cap (truncate.c:243-279; offset is bytes, inode.c:1977); 2^30..2^31 sets both type bits = type 3. Confirmed.
- UDF-VAL-EXTENT-017, v2.6.12: an empty file truncated larger steps `extoffset -= adsize` before the AD area (truncate.c:245-249) and reads memory before it; the result depends on that memory (unsettled by source).
- UDF-SPACE-002 (v4.4): v4.4 fs/udf is in the cache (`git show` in the linux v4.4 tree) but was not read for this trace: unobserved.
- UDF-VAL-EXTENT-013: v2.6.12 allocates AED blocks with no inode (inode.c:1589) and frees them with one (truncate.c:176): under-count confirmed in form; exact value unobserved. v3.1 route: v3.1 fs/udf is in the cache (`git show` in the linux v3.1 tree) but was not read for this trace: unobserved.
- UDF-VAL-EXTENT-013/072, v2.6.12 udf_update_inode (inode.c:1292-1440): logicalBlocksRecorded written from i_blocks even for in-ICB; checkpoint never set (block zeroed), so 0. Confirmed. Uid/gid are stored only when different from the mount's `s_uid`/`s_gid`, else left 0 (inode.c:1341-1345).
- UDF-SPACE-071, v2.6.12: the block is zeroed before the tag-263 test, so the FE branch is taken (inode.c:1313-1318). Confirmed. SPACE-071 (v3.1): unobserved.
- UDF-VAL-STREAM-001, v5.0: entry zeroed (inode.c:1633), objectSize = i_size, no streamDirectoryICB written: a rewrite drops it. Confirmed by search (no `streamDirectoryICB` in v5.0 inode.c). v5.0 LVID open/close also writes recordingDateAndTime (super.c:1946-2028); UDF-VAL-LVID-004, PERM-095, UDF-VAL-LVID-008, UDF-DMG-SPACE-004 behaviour beyond this was not traced.
- SPACE-072/073 (v2.6.12 freed bitmap/table), UDF-VAL-EXTENT-023 (v2.6.12, v2.6.37), UDF-DMG-NAME-014/096 (v4.4), SPACE-271: allocator, directory and name behaviour, not traced here.

## What the source cannot settle
Which blocks the allocator picks; timing of inode writeback relative to open files; whether fragmentation recipes (AD-009/010/017/033) yield non-contiguous extents (hypothesis: the goal after each file is the other file's block); process umask and time zone of the build VM; behaviour of kernels whose source is not cached.
