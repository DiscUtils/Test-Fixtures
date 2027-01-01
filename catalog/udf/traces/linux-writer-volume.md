# Trace: linux v7.3 fs/udf as a writer (mount-time behaviour and on-disk results)

Pointers are `linux:fs/udf/<file>:<line> <symbol>` (tag v7.3). bs = block size. `ro` / `rw` = read-only / read-write mount. RW_INCOMPAT = `UDF_FLAG_RW_INCOMPAT`: the volume mounted ro can never be remounted rw. Worked values are for bs 512 / 2048 / 4096.

## mount: conditions that refuse rw or force read-only
A forced branch means: the rw mount fails with -EACCES; a ro mount succeeds with RW_INCOMPAT set. The driver does not silently downgrade an rw mount to ro (a `mount` program may retry ro; unobserved here).

| condition | source |
|---|---|
| LVD or FSD domainIdent not `*OSTA UDF Compliant`, or regid flags dirty, or domainFlags hard (bit 0) or soft (bit 1) write protect | super.c:808 udf_verify_domain_identifier |
| partition accessType read-only (1), write-once (2) or none (0). 3, 4 and unknown values are not refused here | super.c:1060 check_partition_desc; ecma_167.h:290-294 |
| partitionContents neither `+NSR02` nor `+NSR03`; no unallocated or freed space table or bitmap (all four extLength 0); any freed table or bitmap; unallocated table and bitmap both | super.c:1060-1106 check_partition_desc |
| map is virtual (1.50 or 2.00) or metadata (2.50) | super.c:1096-1099; super.c:1371-1385 udf_load_partdesc (virtual) |
| root partition flag READ_ONLY | super.c:2292 udf_fill_super |
| LVID minUDFWriteRev > 0x0201 (so every 2.50/2.60 volume written as such) | super.c:2270 udf_fill_super; udf_sb.h:14 |
| no valid LVID (none found, not tag 9, bad tag, or `udf_lvid_valid` fails: numOfPartitions or L_IU >= bs, or 80 + L_IU + 8*N > bs) | super.c:1598-1606 udf_load_logicalvol (message at 1603); super.c:1613 udf_lvid_valid |

Refused for ro too: minUDFReadRev > 0x0260 (-EINVAL, super.c:2262-2269).

Not a refusal:
- LVID integrityType open (dirty volume): rw mounts; flag INCONSISTENT is set and the LVID stays open after unmount (super.c:2081 udf_open_lvid, 2111 udf_close_lvid).
- Sparable map: rw is allowed (no case in check_partition_desc).
- Space bitmap content is not checked at mount. It is checked at first load: the first `s_nr_groups` partition-block bits of bitmap block 0 must be 0, else -EFSCORRUPTED and allocations fail -EIO (balloc.c:31 read_block_bitmap). The space bitmap descriptor tag is not verified there.
- Allocation info is loaded on any mount without RW_INCOMPAT, ro included (super.c:1151). An unreadable unallocated space table ICB fails the mount (super.c:1155-1170).

### Remount
- rw requested on an RW_INCOMPAT volume: -EACCES (super.c:660 udf_reconfigure).
- ro to rw: `udf_open_lvid`; rw to ro: `udf_close_lvid`, after `sync_filesystem` (super.c:652-688). Options given on remount replace flags, uid, gid, umask, mode, dmode; iocharset and utf8 are ignored (super.c:619-640 udf_parse_param).

## mount: what a rw mount writes before any file operation
Only the prevailing LVID (the last valid descriptor of the integrity sequence, followed through nextIntegrityExt; super.c:1630 udf_load_logicalvolint). PVD, LVD, PD, USD, IUVD, TD, AVDP, VRS and FSD are never written. `udf_open_lvid` (super.c:2081), written synchronously:
- impIdent.identSuffix[0] = 0x04 (UNIX), [1] = 0x05 (Linux) (osta_udf.h:278, 295). The identifier string is unchanged.
- integrityType 1 (close) becomes 0 (open). Otherwise unchanged.
- recordingDateAndTime = now; descCRC recomputed over the **existing** descCRCLength; tag checksum recomputed (super.c:2069 udf_finalize_lvid). Tag version, serial and location are unchanged.
- Offsets in the LVID block (N = numOfPartitions): recordingDateAndTime 16 (12 bytes), integrityType 28, uniqueID 40 (8), numOfPartitions 72, lengthOfImpUse 76, freeSpaceTable 80, sizeTable 80+4N, impUse 80+8N. In impUse: impIdent suffix at +24/+25, numFiles +32, numDirs +36, minUDFReadRev +40, minUDFWriteRev +42, maxUDFWriteRev +44 (udf_sb_lvidiu, super.c:109). N=1: suffix 112/113, numFiles 120, numDirs 124, revisions 128/130/132.

If the mount fails after the open (root ICB unreadable), the LVID is closed again (super.c:2346). The root directory ICB is not written by mounting; atime updates on later reads are VFS policy (unobserved).

### Sync and unmount
- `udf_sync_fs` (super.c:2404): only if the LVID was changed (`s_lvid_dirty`, udfdecl.h:116): new recording time, CRC, checksum. integrityType stays open.
- `udf_close_lvid` (super.c:2111, at unmount of a rw mount, super.c:2396, or remount ro): suffix 0x04/0x05; maxUDFWriteRev raised to 0x0201 if lower (never lowered); minUDFReadRev and minUDFWriteRev raised to `s_udfrev` if lower; integrityType 1, unless the volume was open at mount; time, CRC, checksum.
- `s_udfrev` = minUDFWriteRev at mount (super.c:2278). It rises to 0x0200 only when a new inode is made as an EFE, which needs minUDFReadRev >= 0x0200 (ialloc.c udf_new_inode; super.c:2280-2283).
- Unclean cut (no unmount): LVID open; counters and free space as of the last sync; type 1 preallocated extents past EOF may remain (see files). The write order of other blocks is page-cache order (unobserved).

## write: tags and CRC
- `udf_new_tag(data, ident, version, serial, location, length)` sets those fields, then `udf_update_tag`: descCRCLength = length - 16, descCRC = CRC-ITU-T (seed 0) from byte 16, tagChecksum = byte sum of bytes 0-3 and 5-15 (misc.c:259, 269, 280).
- Tag version: 3 if `s_udfrev` >= 0x0200, else 2, for FE/EFE/USE (inode.c:1944), new FIDs (namei.c:296), AED (inode.c:1996 udf_setup_indirect_aext), EA header (misc.c:27 udf_add_extendedattr). LVID, sparing table and rewritten existing FIDs keep their version.
- Serial: FE/EFE/USE and EA header take the FSD's tagSerialNum (super.c:850; inode.c:1947). New FIDs and AEDs use 1.
- tagLocation: the partition-relative logical block of the descriptor (FID: the block where the FID starts).
- The driver has no multiple-copy or reserve update for any of these.

## write: file entry (FE / EFE / unallocated space entry)
`udf_write_inode` (inode.c:1748) zeroes the whole block, then rebuilds it from the in-core inode. **Any rewrite drops** what the inode does not hold: extendedAttrICB, recordFormat, displayAttr, recordLength, parentICB, all ICB flag bits other than the allocation type and setuid/setgid/sticky (inode.c:1934-1941, the flags are read from the zeroed buffer), the foreign impIdent.
- Form: EFE for new inodes when minUDFReadRev >= 0x0200, else FE (ialloc.c udf_new_inode). An existing inode keeps its form.
- ICB: strategy 4, numEntries 1; an inode read with strategy 4096 gets 4096, parameter 1, numEntries 2 (inode.c:1908). File type from the Linux mode, so type 0 (unspecified) is rewritten as 5.
- permissions: other/group/user rwx in bits 0-2, 5-7, 10-12, plus the preserved extra bits (chattr, delete); new inodes have U_CHATTR, DELETE bits follow the write bits (inode.c:1699 udf_update_extra_perms, also on chmod).
- fileLinkCount: directory nlink-1; hidden inode 0; else nlink (inode.c:1804-1810).
- informationLength = i_size; EFE objectSize = i_size + stream length (inode.c:1872).
- logicalBlocksRecorded: 0 for in-ICB; else data blocks charged to the inode (preallocation included; FE and AED blocks not) (inode.c:1841-1845).
- impIdent `*Linux UDFFS`, suffix 04 05; uniqueID; checkpoint preserved (new inodes 1); times as type 1 local time `0x1000 | (tz & 0x0FFF)` with microseconds (udftime.c udf_time_to_disk_stamp; tz = `sys_tz`, the value on the build host is unobserved). EFE createTime is lowered to the earliest of the three other times (inode.c:1740 udf_adjust_time).
- EFE streamDirectoryICB is written back (extLength forced to bs) when the inode had one (inode.c:1874-1881). Linux never creates streams. A FE has no such field.
- CRC length = header (176 FE, 216 EFE) + L_EA + L_AD - 16.
- Offsets: FE informationLength 56, LBR 64, times 72/84/96, checkpoint 108, extendedAttrICB 112, impIdent 128, uniqueID 160, L_EA 168, L_AD 172, data 176. EFE objectSize 64, LBR 72, times 80/92/104/116, checkpoint 128, streamDirectoryICB 152, impIdent 168, uniqueID 200, L_EA 208, L_AD 212, data 216.
- Unallocated space entry (tag 263, file type 1): lengthAllocDescs then the descriptors from byte 40; CRC length = 24 + L_AD (inode.c:1772-1782, 1951-1955).

## write: unique ID and LVID counters
- New inode: uniqueID = LVHD uniqueID, then the counter is incremented; when the low 32 bits become 0 it adds 16 more (0xFFFFFFFF is handed out, the stored next value has low half 0x10) (super.c:2145 lvid_get_unique_id). The root keeps what it has.
- Hard link: the new FID's ADImpUse uniqueID is a **freshly consumed** counter value, not the inode's (namei.c:745). All other FIDs carry the low 32 bits of the target's uniqueID; `..` carries the parent's (namei.c udf_mkdir).
- numFiles/numDirs: +1/-1 per create, mknod, symlink, link, unlink (files) and mkdir, rmdir (dirs) (namei.c:331 udf_add_fid_counter). Counted from the stored values, never recomputed.

## mount option: allocation type (adinicb, noadinicb, shortad, longad)
- Defaults: USE_AD_IN_ICB and STRICT only (super.c:241 udf_init_options), so new files are in-ICB and spill to long_ad. `shortad` sets and `longad` clears USE_SHORT_AD; `noadinicb` clears in-ICB (super.c:550-564).
- New inode: in-ICB if the flag is set, else short_ad if SHORT_AD, else long_ad (ialloc.c udf_new_inode). Existing inodes keep their type. ext_ad (20 bytes) is never written.
- short_ad: 8 bytes (length, position). long_ad: 16 bytes (length, block, partition reference), impUse zeroed (inode.c:2160 udf_write_aext). So UDF long_ad impUse flags (ERASED, unique ID) are lost on any rewritten descriptor.
- Allocation on the inode's own partition; type bits 0 recorded, 1 allocated not recorded, 2 hole (location 0, partition 0 in the hole-extension path, inode.c:518 udf_do_extend_file), 3 next AED.

## mount option: uid, gid, umask, mode, dmode, nostrict, charset, bs, lastblock
- Unset uid/gid on disk (0xFFFFFFFF) reads as the mount's uid/gid (default overflow id 65534) and a later rewrite **stores that number**. `uid=N` also overrides every on-disk uid, so rewrites store N; `uid=forget` writes 0xFFFFFFFF (same for gid) (inode.c:1495-1510, 1787-1795). chown to another id fails under `uid=N` (file.c:215 udf_setattr).
- `umask=`, `mode=`, `dmode=` change the in-core mode, which a rewrite stores as permissions (inode.c:1510-1521).
- `nostrict`: deleted FIDs keep their ICB (strict, the default, zeroes all 16 bytes; namei.c:321-327); AED previousAllocationExtentLocation is filled in (strict leaves 0; inode.c:1996 udf_setup_indirect_aext); AED CRC covers the descriptors (see AED).
- `iocharset=`/`utf8`: decides how name bytes are decoded before encoding (see names).
- `bs=` (512, 1024, 2048, 4096): sets the only size tried; without it sizes are probed from the device's logical block size, doubling to 4096 (super.c udf_fill_super). `lastblock=`, `anchor=`, `session=`, `novrs` select where the volume is found and where the VAT is searched; they change no written bytes (writes are bounded by partitionLength). `unhide`, `undelete`: view only.

## block size thresholds
| limit | 512 | 2048 | 4096 |
|---|---|---|---|
| largest in-ICB data, FE (bs-176-L_EA) | 336 | 1872 | 3920 |
| largest in-ICB data, EFE (bs-216-L_EA) | 296 | 1832 | 3880 |
| data short_ads in FE before the AED link (floor((bs-176)/8)-1) | 41 | 233 | 489 |
| data long_ads in FE (floor((bs-176)/16)-1) | 20 | 116 | 244 |
| data short_ads in EFE | 36 | 228 | 484 |
| data long_ads in EFE | 17 | 113 | 241 |
| data short_ads per AED (floor((bs-24)/8)-1) | 60 | 252 | 508 |
| data long_ads per AED | 29 | 125 | 253 |
| largest extent (0x40000000 - bs) | 0x3FFFFE00 | 0x3FFFF800 | 0x3FFFF000 |
| blocks covered by bitmap block 0 ((bs-24)*8) | 3904 | 16192 | 32576 |

The AD-count rows follow `udf_add_aext`: a new AED is chained when offset + 2*adsize > bs (inode.c:2129); the slot then taken holds the type 3 link with length bs.

## write: allocation extent descriptor (AED)
- Block from the inode's partition near the current block, zeroed, tag 258, L_AD 0 then counted up; the AED header is 24 bytes (inode.c:1996 udf_setup_indirect_aext, 2129 udf_add_aext).
- CRC length: with STRICT and `s_udfrev` < 0x0201 it is 8 (header only); else 8 + L_AD (inode.c:2080 __udf_add_aext; inode.c:2160 udf_write_aext; truncate.c:174 udf_update_alloc_ext_desc; inode.c:2352 udf_delete_aext).
- Truncation frees an AED emptied of extents and shortens L_AD (truncate.c:197 udf_truncate_extents). Delete of the last descriptor in an AED frees the AED (inode.c:2352).

## write: space allocation, bitmap
- `udf_new_block` picks bitmap, then table, else -EIO (balloc.c, end of file). Free = bit 1. Bit b of the partition is at bit position b+192 of the bitmap (the 24-byte header).
- Search from a goal: the goal bit; then the next free bit up to the next 64-bit boundary; then the next byte 0xFF (backing up to 7 bits); then any free bit; then other bitmap blocks (balloc.c:223 udf_bitmap_new_block). Goal for data: after the last allocated block, else the ICB block + 1; for an ICB: the directory's ICB block.
- Only the bitmap bits change: the SBD header, numOfBits and tag are not rewritten. Freed block contents are not erased.
- LVID freeSpaceTable is adjusted by the block count (balloc.c:107 udf_add_free_space), with no bound check against numOfPartitions: with N smaller than the map index the write lands in the sizeTable/impUse area.
- Multi-partition caveats: the bitmap block address is resolved through the **FSD's partition** `s_partition` (balloc.c:41), not the allocating one; bitmap frees and table frees credit freeSpaceTable[s_partition] (balloc.c:163, 378). Behaviour on a second partition is therefore suspect; unobserved on an image.

## write: space allocation, unallocated space table
- Allocation takes one block from the start of the extent nearest the goal, shrinking or deleting it (balloc.c:562 udf_table_new_block; preallocation: udf_table_prealloc_blocks).
- Free: merged into an adjacent extent (keeping that extent's type; capped at 0x40000000-bs) or appended as type 0; if the table's ICB or AED is full, one freed block becomes the new AED (balloc.c:361 udf_table_free_blocks).
- The table is rewritten as a USE (tag 263) by `udf_write_inode`, with its existing allocation type. LVID free space is adjusted the same way as for bitmaps.

## write: files (data, growth, truncate, preallocation)
- In-ICB stays while offset_of_data + end <= bs (equal fits). Beyond that `udf_expand_file_adinicb` switches to short_ad or long_ad per mount flags and allocates blocks (file.c:89 udf_file_write_iter; inode.c:402). Truncating down never returns a file to in-ICB (inode.c:1280 udf_setsize).
- Truncate up or write past EOF: the last extent is rounded to bs and then holes are type 2 extents of at most 0x40000000-bs each; within the last block the extent length is just lengthened (inode.c:656 udf_extend_file, 518). The final extent length is the exact byte count, not a block multiple.
- Writing at the end preallocates up to 8 blocks as a type 1 extent (inode.c:1021 udf_prealloc_extents; udfdecl.h:19). The last writer's close frees it and cuts the tail to i_size (file.c:175 udf_release_file; truncate.c udf_discard_prealloc, udf_truncate_tail_extent). A cut while the file is open leaves it.
- Truncate down: the tail extent is shortened, whole blocks freed, type 1 remainder becomes type 2 (truncate.c:25 extent_trunc).
- Adjacent extents are merged and split (inode.c:957 udf_split_extents, 1117 udf_merge_extents); exact shapes after random writes are unobserved.
- There is no fallocate operation (file.c udf_file_operations has none), so type 1 extents cannot be requested directly.
- Unlinked inode on eviction: truncated to 0, FE written with link count 0, its block freed (inode.c:134 udf_evict_inode; ialloc.c udf_free_inode). The old FE bytes stay on disk in the free block.

## write: directories and FIDs
- FID = 38 bytes + L_IU + L_FI, padded to 4 (entry for `..`: 40). New FID: fileVersionNum 1, L_IU 0, tag serial 1, CRC length = entry length - 16 (includes padding) (namei.c:220 udf_fiiter_add_entry; directory.c udf_copy_fi_to_bufs).
- Slot reuse: the first deleted FID whose length **equals** the new length, anywhere in the directory; it keeps its tag version and location, gets serial 1, version 1, L_IU 0 (namei.c:243). Otherwise append. Directories never shrink on delete.
- In-ICB directory expands when bs - data_offset - size < new length (namei.c:260 udf_fiiter_add_entry): a block is allocated, the FIDs are copied, their tagLocation set to the new block, and the type becomes short_ad or long_ad (namei.c:133 udf_expand_dir_adinicb).
- Appending to a block directory: an entry may straddle two blocks; the last extent's length equals the directory size exactly (namei.c:281; directory.c:460 udf_fiiter_append_blk). A straddling FID's tagLocation is the first block.
- FID ICB: extLength = bs, location of the target, ADImpUse uniqueID.
- unlink/rmdir set bit 0x04 (deleted), strict zeroes the ICB; identifier bytes stay. rename copies version, characteristics and ICB into the new (or reused) FID, then deletes the old one, and rewrites `..` for a moved directory (namei.c:765 udf_rename). HIDDEN is never set by Linux.

## write: names
`udf_name_to_CS0` (unicode.c): compression ID 8 while every code point <= 0xFF, otherwise the whole name restarts as ID 16; code points above the BMP become surrogate pairs; invalid UTF-8 becomes `?`; nothing else (no illegal-character translation) is changed. Maximum CS0 length 255 bytes (udfdecl.h:44): 254 one-byte or 127 two-byte units; longer gives -ENAMETOOLONG. With `iocharset=` other than utf8 the NLS table decodes the bytes (BMP only). A compression ID 16 is chosen only when needed, so Linux never writes an all-Latin-1 name as ID 16.

## write: symlinks
`udf_symlink` (namei.c:570). Path components: leading `/`(s) give one type 1 component (4 bytes, length 0); `.` type 4, `..` type 3, names type 5 with CS0 identifier; component version 0. informationLength = encoded length.
- In-ICB (default): capacity bs - data_offset (FE 336 / 1872 / 3920, EFE 296 / 1832 / 3880); longer gives -ENAMETOOLONG, no expansion.
- With `noadinicb`: one data block, capacity bs, extent cut to the exact length (namei.c:646). A symlink over more than one extent is never written.

## write: device nodes, FIFOs, sockets
`mknod` refuses major or minor above the old 8-bit range (namei.c udf_mknod, `old_valid_dev`). Block and character devices get an EA space: header (tag 262, 24 bytes, CRC length 8, impAttrLocation and appAttrLocation 0xFFFFFFFF) and attribute type 12 subtype 1, attrLength 56 = 24 + 32 impUse regid `*Linux UDFFS` 04 05, then major, minor (le32). L_EA = 80 (misc.c:27 udf_add_extendedattr; inode.c:1813-1836). No other extended attribute is ever written; Linux has no xattr write here. FIFO and socket: file types 9 and 10, no EA.

## partition map: type 1
Physical block = partition start + logical block; no bound check of reads against partitionLength (partition.c:25-40 udf_get_pblock). Writes go there. Allocations are bounded by partitionLength (balloc.c).

## partition map: sparable
- rw allowed. Reads and writes of partition block b: packet = b rounded down to packetLength; if the **first** loaded table maps the packet, sector = mappedLocation + (b mod packetLength), else partition start + b; the scan stops at an origLocation >= 0xFFFFFFF0 or above the packet (partition.c:107 udf_get_pblock_spar15). origLocation is partition-relative; mappedLocation is an absolute block.
- The kernel never remaps on a write error. The only writer of a sparing table is the ioctl `UDF_RELOCATE_BLOCKS` (CAP_SYS_ADMIN; file.c:150 udf_ioctl): input an absolute block, output the replacement block; **no data is copied** (partition.c:147 udf_relocate_blocks).
  - Already mapped packet: returns the mapping, nothing written.
  - Free entry: origLocation 0xFFFFFFFF only. Entry k at the sorted position being 0xFFFFFFFF: origLocation = packet is stored through the pointer into the **first** table's entry; the other tables get only a recomputed CRC (partition.c:183-200). A later free entry: it is moved to sorted position k (memmove) in every loaded table (partition.c:216-245).
  - No free entry, or no table: returns 1, nothing written.
  - Tag CRC length covers the tag plus header and all entries (`udf_update_tag` with sizeof(sparingTable) + n*8); sequenceNum is not changed.
  - Quirks: the partition test is `old_block > root` (the first block is excluded) and it does not check that the map is sparable.
  - Behaviour on a ro mount: unobserved.
- Packet-aligned read-modify-write for CD-RW media is not in fs/udf; unobserved.

## partition map: virtual (VAT)
Never written: rw mount -EACCES, ro sets RW_INCOMPAT (super.c:1371-1385). Lookup only: VAT file entry searched at lastblock down to lastblock-3, then from the device's last block (super.c:1198 udf_find_vat_block, 1224 udf_load_vat). No Linux write route produces or updates a VAT; a VAT image needs another writer.

## partition map: metadata (with bitmap and mirror)
Never written: check_partition_desc forces ro (super.c:1096), and 2.50+ volumes also fail the write-revision gate. The metadata file, mirror and metadata bitmap are not updated; balloc.c has no metadata bitmap handling. The mirror is only read when the main file fails (partition.c udf_get_pblock_meta25). A metadata image needs another writer (mkudffs or NetBSD).

## not settled by the source
- Block layer and page-cache write order, and what reaches the medium at a cut.
- `sys_tz` of the build host (hence the timestamp timezone field); VFS atime updates.
- Bitmap and free-space behaviour on volumes with two writable partitions.
- Outcome of `mknod` when the EA does not fit in the ICB.
- Extent shapes after interleaved or random writes.
