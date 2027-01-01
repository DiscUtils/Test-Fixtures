# Trace: linux v7.3 fs/udf, area file (reader)

Source `linux` v7.3, path `fs/udf/`. Pointers are `linux:fs/udf/<file>:<line> <symbol>`. Struct offsets are computed from the packed structs in `ecma_167.h` (tag = 16 bytes); they match ECMA-167 4/14 and are derived, not printed in the source. Outcomes are for `mount -t udf -o ro` of the image unless said otherwise.

## check: tag read (udf_read_tagged, used for every descriptor of this area)
- Block 0xFFFFFFFF: NULL, no message. linux:fs/udf/misc.c:196 udf_read_tagged. Read failure: NULL. misc.c:199-203.
- tagLocation (tag offset 12, le32) must equal the expected logical block (`loc->logicalBlockNum + offset`), else NULL (debug only). misc.c:210
- Tag checksum (byte 4) = sum of tag bytes 0-15 except byte 4, else NULL with `udf_err`. misc.c:217, :280 udf_tag_checksum
- descVersion (tag offset 2) must be 2 or 3, else NULL. misc.c:225
- descCRCLength + 16 > blocksize: NULL. misc.c:233. descCRC (offset 8) = CRC-ITU-T of bytes 16..16+descCRCLength; mismatch: NULL (debug only). misc.c:238
- Result for every caller: a descriptor failing any check is read as absent (`bh == NULL`); `*ident` is set from tagIdent before the location check. misc.c:208
- `udf_read_ptagged` maps (partition, block + offset) to a physical block with `udf_get_lb_pblock` and expects tagLocation = logicalBlockNum + offset. misc.c:251-257. The mapping by partition kind (sparing, VAT, metadata) is area partition: not traced here.

## check: file set descriptor (FSD) location and load
- Location: the LVD's logicalVolContentsUse (LVD offset 248, 16 bytes) is read as a long_ad; only `extLocation` is used (lb_addr: block le32 at +4, partition le16 at +8). `extLength` is ignored. linux:fs/udf/super.c:1586-1589 udf_load_logicalvol
- Only the one FSD at that location is read; `nextExt` and further FSDs of the file set sequence are never followed; the file set number is not compared. super.c:857-884 udf_find_fileset
- Branch: block 0xFFFFFFFF and partition 0xFFFF: `-EINVAL`, mount fails ("No fileset found"). super.c:865-867, :2301-2305
- Branch: `udf_read_ptagged` NULL (read error, bad checksum, bad CRC, bad tagLocation, bad version): `-EIO`, mount fails. super.c:869-871
- Branch: tag ident not TAG_IDENT_FSD (256): `-EINVAL`, mount fails. super.c:872-875
- Side effect: `s_partition` = the FSD's partition reference number. super.c:880
- udf_load_fileset: runs `udf_verify_domain_identifier` on `domainIdent` (FSD offset 416, regid: flags, ident[23], suffix[8]); root = `rootDirectoryICB.extLocation` (FSD offset 400, long_ad; its extLength is not checked, so a zero-length root ICB extent is accepted); `s_serial_number` = the FSD tag's tagSerialNum. super.c:840-855
- udf_verify_domain_identifier: ident not starting with UDF_ID_COMPLIANT ("*OSTA UDF Compliant"): warn "Not OSTA UDF compliant"; regid flags bit 0 (dirty): warn "Possibly not OSTA UDF compliant"; domainFlags (suffix byte 2) bit 0 hard or bit 1 soft write protect: warn. Each case: rw mount `-EACCES` (refused); ro mount continues with UDF_FLAG_RW_INCOMPAT set (a later rw remount is refused). super.c:808-837
- FSD `streamDirectoryICB` (offset 464) is not read by `udf_load_fileset`; Linux exposes no stream. super.c:840-855
- Revision flags after load: minUDFReadRev (LVID impl use) > UDF_MAX_READ_VERSION: `-EINVAL`; minUDFWriteRev > UDF_MAX_WRITE_VERSION: rw `-EACCES`, ro sets RW_INCOMPAT; minUDFReadRev >= UDF_VERS_USE_EXTENDED_FE / UDF_VERS_USE_STREAMS set write-side flags only; reading an EFE depends on the tag ident, not on these. super.c:2252-2284 udf_fill_super. No LVID: the block is skipped. super.c:2252

## check: root ICB open (udf_iget of rootdir)
- `udf_iget(sb, &rootdir)` -> `__udf_iget(hidden=false)`; inode number = physical block of the root ICB; a cached inode with a different `i_hidden`: `-EFSCORRUPTED`. linux:fs/udf/inode.c:1967-1994 __udf_iget
- Any `udf_read_inode` error: "Error in udf_iget", mount fails with that errno. super.c:2323-2329
- The root's file type is not checked in this path: the root is whatever `udf_read_inode` accepts. super.c:2323-2332 (unobserved: the VFS result when the root is not a directory).

## check: ICB location and bounds (udf_read_inode start)
- partitionReferenceNum >= `s_partitions`: `-EIO`. inode.c:1363-1367 udf_read_inode
- logicalBlockNum >= `s_partmaps[ref].s_partition_len`: `-EIO`. inode.c:1369-1374
- `udf_read_ptagged(iloc, 0)` NULL: `-EIO`. inode.c:1388-1392
- ident not FE (261), EFE (266) or USE (263): `-EIO`. inode.c:1394-1399. (USE accepted here for space-table inodes; see USE below.)

## check: ICB tag strategy and indirect entries
- ICB tag is at descriptor offset 16: priorRecordedNumDirectEntries 16, strategyType 20, strategyParameter 22, numEntries 24, reserved 26, fileType 27, parentICBLocation 28, flags 34. ecma_167.h:494-503
- strategyType == 4096: block `iloc + 1` is read with `udf_read_ptagged`. inode.c:1404-1407
  - ident IE (259) and an indirectEntry whose `indirectICB.extLength` (descriptor offset 36) != 0: `i_location` = `indirectICB.extLocation` (offset 40: block le32, partition le16) and the read restarts at `reread` (bounds checks again). inode.c:1408-1428
  - Nesting limit UDF_MAX_ICB_NESTING = 1024: the 1025th redirect gives `-EIO`. inode.c:1344, :1419-1425
  - Block+1 has no valid tag, is not an IE, or the IE's extLength is 0: no redirect; the FE/EFE in block 0 is used (`i_strat4096 = 1`). inode.c:1430, :1436-1439
  - The IE's own icbTag (fileType, numEntries) is not examined; the FE's priorRecordedNumDirectEntries, strategyParameter, numEntries, parentICBLocation are never read.
  - Terminal entries (TE 260) are never looked for; a chain ends where the IE is absent or its extLength is 0.
- strategyType == 4: `i_strat4096 = 0`. Any other value (0, 1, 2, 3, 4097...): `-EIO` "unsupported strategy type". inode.c:1431-1435. The check is on the first descriptor read, as a `fileEntry` overlay, and again on each redirected ICB.
- Alloc type = `icbTag.flags & 7` (descriptor offset 34): 0 short, 1 long, 3 in-ICB accepted; 2 (extended ad) and 4-7: `-EIO`. inode.c:1441-1448; ecma_167.h:529-533. Linux has no ext_ad reader (`udf_current_aext` default returns `-EINVAL`). inode.c:2311-2313

## check: FE, EFE and USE layout choice
- EFE (266): `i_efe = 1`; the bytes after the 216-byte entry copied to `i_data` (blocksize - 216). inode.c:1456-1465
- FE (261): `i_efe = 0`; bytes after the 176-byte entry copied (blocksize - 176). inode.c:1466-1474
- USE (263): `i_use = 1`; `i_lenAlloc` = `lengthAllocDescs` (offset 20); if > blocksize - 24: `-EFSCORRUPTED`; returns success before uid, mode, times and file type are processed. inode.c:1475-1494
- FE offsets (derived): icbTag 16 (20 bytes), uid 36, gid 40, permissions 44, fileLinkCount 48, recordFormat 50, recordDisplayAttr 51, recordLength 52, informationLength 56, logicalBlocksRecorded 64, accessTime 72, modificationTime 84, attrTime 96, checkpoint 108, extendedAttrICB 112, impIdent 128, uniqueID 160, lengthExtendedAttr 168, lengthAllocDescs 172, EAs then ADs from 176. ecma_167.h:560-583
- EFE offsets (from ECMA-167 4/14.17; the struct text was not read): informationLength 56, objectSize 64, logicalBlocksRecorded 72, accessTime 80, modificationTime 92, createTime 104, attrTime 116, checkpoint 128, extendedAttrICB 136, streamDirectoryICB 152, impIdent 168, uniqueID 200, lengthExtendedAttr 208, lengthAllocDescs 212, EAs then ADs from 216. Fields used: inode.c:1556-1580.
- Never read by Linux: recordFormat, recordDisplayAttr, recordLength, extendedAttrICB, impIdent, checkpoint (stored only). An EFE is read in any revision and an FE likewise (no revision check).

## check: length sanity (end of the fixed-field parse)
- `i_lenEAttr > blocksize` or `i_lenAlloc > blocksize`: `-EIO`. inode.c:1588-1589
- alloc_offset + `i_lenAlloc` > blocksize (alloc_offset = 176 or 216 + lengthExtendedAttr; 24 for USE): `-EIO`. inode.c:1591-1592; udfdecl.h:46-55 udf_file_entry_alloc_offset
- In-ICB (alloc type 3): `i_lenAlloc != informationLength`: `-EIO`; `informationLength > blocksize - alloc_offset`: `-EIO`. inode.c:1594-1604
- `lengthAllocDescs` need not be a multiple of the AD size; a trailing partial AD is ignored (see ADs).
- fileLinkCount (offset 48) == 0: `-ESTALE` for a normal inode (hidden inodes get 1). inode.c:1525-1533. A directory's nlink gets +1. inode.c:1611
- `i_size = informationLength`; `i_blocks = logicalBlocksRecorded << (bits - 9)`. inode.c:1535-1539, :1556
- EA area content is not validated here; only `udf_get_extendedattr` reads it (device EA). inode.c:1654-1664

## check: file types (ICB tag fileType, descriptor offset 27)
- 0x00 UNDEF, 0x05 REGULAR, 0xF8 VAT20, 0xF9 REALTIME: regular file ops, S_IFREG. inode.c:1613-1621
- 0x04 DIRECTORY: directory ops, S_IFDIR. inode.c:1607-1612
- 0x06 BLOCK, 0x07 CHAR: S_IFBLK / S_IFCHR; need a device-specification EA (type 12, subtype 1), else `-EIO`. inode.c:1622-1627, :1654-1664
- 0x09 FIFO, 0x0A SOCKET: `init_special_inode`. inode.c:1628-1633
- 0x0C SYMLINK: symlink ops; mode forced `S_IFLNK | 0777` (permissions and mode options do not apply). inode.c:1634-1639
- 0xFA main, 0xFB mirror, 0xFC bitmap (metadata files): accepted, no operations set (debug line only). inode.c:1640-1648
- Any other value (0x01 USE, 0x02 PIE, 0x03 IE, 0x08 EA, 0x0B TE, 0x0D STREAMDIR, 0x0E-0xF7, 0xFD-0xFF): `-EIO` "unknown file type". inode.c:1649-1653. A stream directory is never opened by Linux.
- Device EA lookup `udf_get_extendedattr(inode, 12, 1)`: needs `i_lenEAttr` != 0, EAHD tag ident and tagLocation == ICB logical block (EAHD checksum and CRC not checked); the walk is bounded by attrLength checks. linux:fs/udf/misc.c:128-176

## check: permissions, uid, gid and mode options
- uid (offset 36): 0xFFFFFFFF (UDF_INVALID_ID) or mount flag UDF_FLAG_UID_SET: `i_uid = s_uid`; else the on-disk value. Same for gid (offset 40) with GID_SET. inode.c:1497-1510
- `uid=` / `gid=` argument: a decimal number (invalid kuid: `-EINVAL`), `forget` (sets the FORGET flag; no read effect), `ignore` (no effect); else `-EINVAL`. super.c:562-593
- Mode: not a directory and `mode=` given: `i_mode = s_fmode`; directory and `dmode=` given: `s_dmode`; else `udf_convert_permissions`. Then `i_mode &= ~s_umask`. inode.c:1512-1520; super.c:594-596, :640-645 (`mode`, `dmode` masked with 0777; `umask` any u32)
- udf_convert_permissions: other rwx = permission bits 0-2 (O_EXEC 0x1, O_WRITE 0x2, O_READ 0x4); group = bits 5-7 >> 2 (G_EXEC 0x20, G_WRITE 0x40, G_READ 0x80); user = bits 10-12 >> 4 (U_EXEC 0x400, U_WRITE 0x800, U_READ 0x1000); ICB flags SETUID 0x40, SETGID 0x80, STICKY 0x100 add S_ISUID, S_ISGID, S_ISVTX. CHATTR and DELETE bits do not affect the mode. inode.c:1680-1697; ecma_167.h:586-600
- `i_extraPerms` = permissions & ~(the nine mapped rwx bits); used on write-back only. inode.c:44-46, :1521
- Other ICB flag bits (sorted 0x8, nonrelocatable 0x10, archive 0x20, contiguous 0x200, system 0x400, transformed 0x800, multiversions 0x1000, stream 0x2000) are ignored by the reader. ecma_167.h:534-544

## check: timestamps
- FE: atime (offset 72), mtime (84), ctime = attrTime (96); no creation time. EFE: atime 80, mtime 92, attrTime 116 as ctime; `createTime` (104) kept in `i_crtime` (whether it is shown: unobserved). inode.c:1542-1547, :1559-1565
- udf_disk_stamp_to_time: type = typeAndTimezone >> 12; type 1 (local): offset = sign-extended 12-bit minutes, -2047 (unspecified) taken as 0; other types: offset 0. seconds = `mktime64(year, month, day, hour, minute, second)` - offset*60. No range check of fields. linux:fs/udf/udftime.c:29-48
- Sub-second: nsec = 1000 * (centiseconds*10000 + hundredsOfMicroseconds*100 + microseconds) only if all three < 100, else 0. udftime.c:50-60. No leap seconds. udftime.c:17-21
- The FSD recordingDateAndTime is not read here.

## check: allocation descriptors: short, long, in-ICB (udf_current_aext, udf_next_aext)
- Start in the ICB (`bh == NULL`): pointer = `i_data + (offset - alloc_offset) + i_lenEAttr`; limit `alen = alloc_offset + i_lenAlloc`; first offset = alloc_offset. inode.c:2269-2277
- In an allocation extent descriptor block (`bh` set): first offset 24 (tag 16 + previousAllocExtLocation 4 + lengthAllocDescs 4); limit 24 + `lengthAllocDescs`; overflow or limit > blocksize: -1 (error). inode.c:2278-2289
- Short ad (8 bytes: extLength le32, extPosition le32): `offset + 8 > alen`: end of list (0); `extLength == 0`: end of list (terminator, even if `lengthAllocDescs` is larger); type = extLength >> 30; length = extLength & 0x3FFFFFFF; partition = the inode's own ICB partition. linux:fs/udf/directory.c:500-521 udf_get_fileshortad; inode.c:2293-2302
- Long ad (16 bytes: extLength, lb_addr block le32 + partition le16, impUse[6]): same two end conditions; block and partition from the AD; impUse not read. directory.c:523-543 udf_get_filelongad; inode.c:2303-2310
- Partition reference in a long AD >= `s_partitions`: `-EFSCORRUPTED`. inode.c:2316-2321
- In-ICB files never walk ADs: `udf_read_folio` and `udf_readahead` branch first; `udf_bmap` returns -EINVAL. inode.c:222-246, :315-322. In-ICB data = `i_data + i_lenEAttr` for `i_size` bytes. inode.c:212-220
- Extent types (top 2 bits): 0 recorded+allocated, 1 not recorded+allocated, 2 not recorded+not allocated, 3 next extent of allocation descriptors. ecma_167.h:761-766
- Type 3: `udf_next_aext` jumps: `epos->block = eloc`, offset 24, `sb_bread` of that block; its tag (ident, checksum, CRC, tagLocation) is NOT verified. More than UDF_MAX_INDIR_EXTS = 16 jumps while reading one AD: `-EFSCORRUPTED`; unreadable block: `-EIO`. inode.c:2216, :2229-2253. The AED's previousAllocExtLocation is not read; the type-3 AD's own length is not checked against the block; the AED's `lengthAllocDescs` limits the walk.
- Types 1 and 2 on read: only type 0 maps (`UDF_BLK_MAPPED`); types 1 and 2 give no physical block, the block reads as a hole (zeros). inode.c:371-375 udf_map_block
- The file size is `informationLength`, not the sum of extent lengths; extent lengths need not be block multiples; extents are consumed in list order, overlapping or out-of-order extents are not checked. inode.c:2477-2490

## check: block mapping of a file (inode_bmap)
- bcount = block << blocksize_bits; the walk starts at the ICB (`pos->block = i_location`, offset 0, `bh = NULL`) or at the extent cache. inode.c:2466-2475
- Loop `udf_next_aext` until `lbcount > bcount`; err < 0: returned (the page read fails); err == 0 (list ends before the block): `offset = (bcount - lbcount) >> bits`, `i_lenExtents = lbcount`, returns 0 (unmapped). inode.c:2476-2486
- Found: offset in extent = `(bcount + elen - lbcount) >> bits`; physical block = `udf_get_lb_pblock(eloc, offset)`. inode.c:2490; :371-373. `informationLength` larger than the extents: tail reads as zeros; smaller: the VFS cuts the read at `i_size`.

## check: mount options that change reading in this area
- `mount:uid=<n>`, `mount:gid=<n>`: owner of every inode. inode.c:1499-1510; super.c:562-593. `=forget` and `=ignore`: no read effect. super.c:569-589
- `mount:umask=<n>`: `i_mode &= ~umask` for every inode (default umask: unobserved). inode.c:1520; super.c:594-596
- `mount:mode=<n>`: mode of every non-directory (& 0777, before umask; overwritten for symlinks). inode.c:1512-1514, :1638; super.c:640-642
- `mount:dmode=<n>`: mode of every directory. inode.c:1515-1517; super.c:643-645
- `mount:novrs`, `mount:bs=` (512, 1024, 2048, 4096 only, else `-EINVAL`), `mount:session=`, `mount:lastblock=`, `mount:anchor=`: how the volume is found (areas volume). super.c:534-543, :600-612
- `mount:unhide`, `mount:undelete`: directory entries (area directory). super.c:544-549
- `mount:adinicb` / `noadinicb`, `mount:shortad` / `longad`: write form only, none on reading. super.c:550-561
- `mount:volume=`, `mount:partition=`, `mount:fileset=`, `mount:rootdir=`: accepted and ignored; the FSD location always comes from the LVD. super.c:613-618
- `mount:utf8`, `mount:iocharset=`: names only (area directory). super.c:619-639
- `mount:nostrict`: clears UDF_FLAG_STRICT; effect not in this area. super.c:597-599
- No option changes the strategy, indirect-entry or file-type checks.

## check: read-write refusals from this area
- FSD domain identifier non-compliant, dirty or write-protected: rw `-EACCES`, ro mounts with RW_INCOMPAT. super.c:808-837
- A rw mount opens the LVID (`udf_open_lvid`) after the FSD is found and before the root is read. super.c:2315-2323

## unobserved
- Other users of FSD `nextExt` and `streamDirectoryICB`.
- The `extendedFileEntry` struct text (EFE offsets from ECMA-167 4/14.17).
- Values of UDF_MAX_READ_VERSION and UDF_MAX_WRITE_VERSION; the default umask.
- `udf_get_block` handling past the last extent; the VFS result when the root is not a directory; whether `createTime` is shown.
- `mktime64` result for out-of-range timestamp fields (month 0, day 0, year 0).
