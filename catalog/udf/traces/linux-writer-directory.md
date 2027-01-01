# Trace: linux v7.3 fs/udf as a WRITER, directories, names, symlinks, streams, extended attributes

Source `linux` v7.3, `fs/udf/`; pointers are `linux:fs/udf/<file>:<line> <symbol>` (`fs/nls/` written in full). Offsets are from the packed structs; all are source-read, nothing was run. Companion reader trace: `linux-directory.md`. "bs" = block size. FE fixed part 176 bytes, EFE 216 (descCRC covers from byte 16). Block numbers in tags and ADs are partition-relative logical block numbers.

## mount: gates and defaults that shape every write
- Default flags are ADINICB and STRICT only: new files are in-ICB, allocation is long_ad unless `shortad`; `noadinicb` clears in-ICB, `nostrict` clears STRICT, `longad` clears shortad. super.c:253-256, :550-561, :597-599
- Read-write needs minUDFWriteRev <= 0x0201 (UDF_MAX_WRITE_VERSION); 2.50/2.60 volumes are refused rw (`-EACCES`). super.c:2270-2275; udf_sb.h:14
- New inodes are EFE (tag 266) when the LVID minUDFReadRev >= 0x0200, else FE (tag 261). super.c:2280-2281; ialloc.c:47-59. An EFE new inode raises the in-memory revision to 0x0200. ialloc.c:49-50
- Volume-level domain flags and other rw refusals: volume traces.

## tags: serial, location, CRC length written
| structure | tagSerialNum | descVersion | tagLocation | descCRCLength |
|---|---|---|---|---|
| new FID | 1 (not the volume serial) | 3 if revision >= 0x0200 else 2 | block holding the FID's first byte; in-ICB: the directory ICB's block | ALIGN(38+L_IU+L_FI,4) - 16 |
| reused deleted FID | 1 | kept from old | kept | recomputed |
| rewritten existing FID | kept | kept | kept (changed only by dir expansion) | recomputed (entry length - 16, whatever it was) |
| FE/EFE (every rewrite) | FSD tag serial (s_serial_number) | 3 if rev >= 0x0200 else 2 | ICB block | fixed - 16 + L_EA + L_AD |
| EA header descriptor (created) | FSD serial | 3/2 by rev | ICB block | 8 |
| AED (new) | 1 | 3/2 by rev | AED block | 8 (see allocation) |

namei.c:296-301, :242-251; directory.c:373-405 udf_copy_fi_to_bufs; inode.c:1943-1954; super.c:850; misc.c:68-79, :116-120; inode.c:2031-2036. Tag checksum = sum of bytes 0..15 except 4. misc.c:280-289. A rewritten FE has its descVersion and serial re-stamped, whatever it had before.

## FE/EFE written on every inode update (udf_write_inode)
- The whole block is zeroed, then rebuilt from in-memory state plus the saved `i_data` (everything after the fixed header as read: EA space, allocation descriptors). inode.c:1768-1771, :1847-1905
- **Dropped or zeroed on rewrite** (never restored): extendedAttrICB (the code never reads or copies it, so an external EA file is unreferenced and its blocks leak), recordFormat, recordDisplayAttr, recordLength, icbTag priorRecordedNumOfDirectEntries, parentICBLocation and reserved, and every ICB tag flag except the AD type and setuid/setgid/sticky (bits 0-2, 6-8). Sorted, non-relocatable, archive, contiguous, system, transformed, multi-version and stream bits are lost: the OR takes `fe->icbTag.flags` from the zeroed buffer. inode.c:1769, :1934-1942 (absence of extendedAttrICB: grep of fs/udf/*.c)
- Strategy 4 (numEntries 1) or 4096 (strategyParameter 1, numEntries 2). inode.c:1908-1915
- impIdent `*Linux UDFFS`, suffix bytes 4 (UNIX) and 5 (Linux). inode.c:1856-1859, :1895-1898; osta_udf.h:58
- uid/gid: `uid=forget`/`gid=forget` writes 0xFFFFFFFF. inode.c:1787-1795
- permissions = other rwx (bits 0-2), group (5-7), owner (10-12), OR preserved non-rwx bits. inode.c:1797-1802. New inodes add U_CHATTR 0x2000 and DELETE (U 0x4000, G 0x200, O 0x10) where the class has write. ialloc.c:94-95; inode.c:1699-1714. Worked: file 0644 = 0x7884; directory 0755 = 0x7CA5; symlink 0777 = 0x7EF7. chmod recomputes DELETE bits only through udf_file_inode_operations.setattr (regular files); directory, symlink and special inodes have no setattr there, so their DELETE bits stay as at creation. file.c:249-250; namei.c:1017-1028
- fileLinkCount: directory with nlink>0 = nlink - 1; hidden inode 0; else nlink. inode.c:1804-1811
- informationLength = i_size. EFE objectSize = i_size + lenStreams. inode.c:1813, :1871
- logicalBlocksRecorded 0 for in-ICB. inode.c:1840-1845
- checkpoint: 1 on new inodes, else preserved. ialloc.c:93; inode.c:1863, :1902
- uniqueID (64 bit) preserved; new inodes take it from the LVID (below). inode.c:1860, :1899
- EFE createTime = min(createTime, atime, mtime, ctime). FE has no createTime (no File Times EA is written). inode.c:1740-1746, :1884-1892
- File type: 4 directory, 5 regular, 12 symlink, 6 block, 7 char, 9 FIFO, 10 socket. inode.c:1917-1932
- ICB AD type new inodes: 3 in-ICB (default), else 0 short (`shortad`) or 1 long. ialloc.c:97-102
- Deleted inode (nlink 0): data truncated (in-ICB: cleared, L_AD 0), the FE is written and synced with fileLinkCount 0, then its block is freed; the freed block still holds a valid FE/EFE tag (freeing does not wipe it; whether it survives reuse is not decidable). inode.c:134-171 udf_evict_inode

## unique IDs and LVID counters
- Each new inode takes the LVID's LogicalVolumeHeaderDesc uniqueID and advances it; when the low 32 bits become 0 it adds 16. Without an LVID the ID is 0. super.c:2145-2168; ialloc.c:76
- The FID icb.impUse bytes 2-5 (UDF unique ID) get the **low 32 bits** of the target's uniqueID for create, mkdir, symlink, mknod. namei.c:361-362, :463-464
- **link** writes a *new* ID from the LVID (consuming one), not the target's uniqueID. namei.c:743-745
- A failed creation (e.g. symlink too long) has already consumed an ID.
- numFiles/numDirs: +1 create/mknod/symlink/link (files), mkdir (dirs); -1 unlink (files), rmdir (dirs), rename over a target. namei.c:331-344, :367, :468, :525, :561, :751, :882-883
- LVID on close: minUDFRead/WriteRev raised to the in-memory revision, integrity closed (volume traces). super.c:2124-2138

## FID: layout and padding
- Entry = ALIGN(38 + L_IU + L_FI, 4) bytes; padding bytes zero when Linux writes the name. udfdecl.h:131-136; directory.c:381, :391-397
- A new FID has L_IU = 0 (Linux never creates impUse content), fileVersionNum 1, characteristics 0 (files), extent length of the ICB long_ad = **bs** (not the FE's real length), location = target ICB, impUse as above, icb flags bytes 0. namei.c:294-306, :359-363
- Entries are packed back to back and may straddle block boundaries (header or name split); Linux never pads to a block end. namei.c:276-292; directory.c:373-405, :414-425
- tagLocation of a straddling FID = block where it starts. namei.c:273-275, :290-293
- Max entry: ALIGN(38+255,4) = 296, at every bs.
- Entries are never compacted; a directory never shrinks while it exists.

## add entry: placing, reuse of deleted FIDs
1. Name converted first; 0 -> `-ENAMETOOLONG`. namei.c:230-237
2. Scan from offset 0 for the **first** FID with DELETED whose padded length equals the needed length exactly (not larger, not smaller). Reuse it in place: serial 1, fileVersionNum 1, characteristics 0 (then set by caller), L_FI, L_IU 0 (an old L_IU area is overwritten by the name), name + zero padding; tagIdent, descVersion, tagLocation stay. icb is then overwritten by the caller except impUse bytes 0-1 (zero in strict mode; kept under `nostrict`). namei.c:239-253
3. Otherwise append at i_size. Sizes must match: deleted 40-byte slot (L_FI 1-2) takes only a 40-byte entry; a 44-byte slot (L_FI 3-6) only a 44-byte one.
- The reuse search runs before the in-ICB capacity check, so a reuse never forces expansion.

## delete: unlink, rmdir, rename source
- DELETED (0x04) is ORed into fileCharacteristics (DIRECTORY bit stays). Strict mode (default) zeroes all 16 bytes of the icb long_ad; `nostrict` keeps it. L_FI, name, L_IU, impUse, padding, serial, fileVersionNum unchanged; CRC and checksum recomputed. No space is reclaimed; i_size unchanged. namei.c:321-329
- unlink/rmdir first require the FID's icb block to equal the inode (`-EFSCORRUPTED`). namei.c:548-550, :508-510
- rmdir: any FID with L_FI != 0 and not DELETED (hidden ones count) -> `-ENOTEMPTY`. namei.c:477-494. The removed directory's i_size is set 0. namei.c:519

## create, mknod, mkdir, link
- create/mknod: FE as above, FID characteristics 0 (mknod type in the ICB). namei.c:373-387, :406-420
- mkdir: first the child gets its parent FID: L_FI 0, characteristics 0x0A (DIRECTORY|PARENT), length 40, ICB = parent directory (extLength bs, parent's uniqueID low 32); child nlink 2 (on disk fileLinkCount 1). Then the FID in the parent: characteristics 0x02. Parent nlink +1 (parent's FE fileLinkCount +1). namei.c:422-475
- link: FID as create, characteristics 0, unique ID new (above); target fileLinkCount +1. Directories cannot be linked (VFS). namei.c:731-760
- tmpfile + linkat uses the same link path. namei.c:389-404

## rename
- Flags: only RENAME_NOREPLACE; RENAME_EXCHANGE `-EINVAL`. namei.c:776-777
- No existing target: a new FID is added in new_dir (reuse or append, as above), then receives the source's fileVersionNum, fileCharacteristics and the whole 16-byte icb (including the unique ID in impUse); the source FID's L_IU area is **not** carried over (L_IU 0). Then the source FID is re-found and deleted. So a rename within one directory leaves a deleted FID behind (the new name may first reuse an equal-size deleted slot, never the source, which is not yet deleted). namei.c:841-877
- Existing target: the target FID keeps its position, name bytes, L_IU, impUse, serial, tagLocation; only fileVersionNum, characteristics and icb are replaced; source FID deleted; target inode nlink -1. namei.c:831-883
- Directory moved to another parent: only the moved directory's parent FID **icb.extLocation** is rewritten; its extLength and unique ID in impUse remain the OLD parent's. Parent link counts adjusted. namei.c:807-829, :890-905

## new directory in ICB, and expansion (udf_expand_dir_adinicb)
- With default mount a new directory is in-ICB (type 3): FIDs are at FE+176+L_EA (EFE+216+L_EA), L_AD = informationLength. ialloc.c:97-98; namei.c:309-310; directory.c:415-417
- Expands when `bs - (fixed + L_EA) - i_size < needed` (i.e. the entry fits in-ICB while i_size + entry <= bs - fixed - L_EA; exactly full stays). namei.c:259-261

| bs | capacity FE | capacity EFE |
|---|---|---|
| 512 | 336 | 296 |
| 2048 | 1872 | 1832 |
| 4096 | 3920 | 3880 |

(capacity includes the 40-byte parent FID; EFE at 512 holds parent + 256 bytes, so one 296-byte max entry forces expansion.)
- Procedure: allocate one block near the directory ICB (udf_new_block with the ICB block as goal), copy i_size bytes, zero the rest, set AD type to short (`shortad`) or long, one extent of length **i_size** (not rounded), clear the in-ICB bytes, then rewrite each FID's tagLocation to the new block (CRC and checksum recomputed; serial kept). namei.c:133-218
- **Source-read defect (unobserved):** the copy takes `iinfo->i_data`, not `i_data + L_EA` (in-ICB FIDs live at i_data + L_EA). A directory with L_EA > 0 copies the EA bytes as FIDs; the fix-up loop then fails verification. Linux-made directories have L_EA 0, so this needs a field-edited or foreign directory. namei.c:171 vs directory.c:415-417
- `noadinicb` mount: a new directory gets no block until the parent FID is added: it takes the block path below (a block is appended first; i_size 40, extent length 40). namei.c:270-292, :313-314

## directory in blocks: append
- The entry fits in the last block while `bs - (i_size mod bs) >= length` (i_size mod bs = 0 counts as full). Otherwise the last extent is rounded up to a block, one block is mapped (contiguous blocks merge into one extent; a non-contiguous block adds an AD), the FID straddles old and new block (header/name split), and the last extent is trimmed back to i_size. So the directory's extent lengths sum to exactly informationLength, the last extent not block-aligned. namei.c:276-316; directory.c:441-498
- Directories are not preallocated (UDF_MAP_NOPREALLOC). inode.c:487-500
- Worked, bs 2048, 3-character names (FID 44), after parent 40: 45 entries reach 2020 in block 0; the 46th straddles (28 bytes in block 0, 16 in block 1). The first expansion happens at entry 41 for EFE (40+40*44 = 1800; +44 > 1832) and 42 for FE (40+41*44 = 1844; +44 > 1872).

## name encoding (udf_name_to_CS0)
- Byte 0 is the compression ID: 8 while every character <= U+00FF (byte = code point, so U+0080..U+00FF are one byte, not UTF-8); any character > U+00FF restarts the whole name as 16 (big-endian UTF-16). unicode.c:272-366 udf_name_to_CS0
- Characters beyond the BMP become a surrogate pair. unicode.c:320-350
- Limit 255 bytes including the ID: 8-bit <= 254 characters; 16-bit <= 127 UTF-16 units (surrogate pair counts 2). Over -> `-ENAMETOOLONG`. udfdecl.h:44. The VFS/lookup side also limits the UTF-8 name to 254 bytes (namei.c:114-115, UDF_NAME_LEN), so 254 ASCII characters is the longest, U+0100 x127 (254 bytes) the longest 16-bit two-byte form, x128 (256 bytes) refused.
- No illegal-character substitution on write ('/' and NUL cannot arrive from the VFS); '.', '..' are not FIDs you can create. Invalid input sequences (and, with the UTF-8 decoder, encoded surrogates) become '?', one per bad byte. unicode.c:312-317; linux:fs/nls/nls_base.c:56-75
- `iocharset=` mounts decode through the NLS table (BMP only). unicode.c:283-286, :303-309
- Case is preserved; `abc` and `ABC` are distinct FIDs. No duplicate check beyond exact decoded-name match at lookup.

## symlink (udf_symlink)
- FE type 12, permissions 0777 (0x7EF7), AD type as mount (in-ICB by default), FID characteristics 0, FID unique ID = target's inode (low 32). namei.c:570-729, :346-371
- Data = path components: componentType(1), L_CI(1), componentFileVersionNum(2, zero), ident. namei.c:653-702
  - leading '/' (any number): one type 1, L_CI 0 (type 2 is never written). namei.c:649-658
  - `.` type 4, `..` type 3, L_CI 0; other names type 5 with a CS0 identifier (compression ID + bytes, as FID names; L_CI <= 255). namei.c:674-699
  - repeated and trailing slashes are dropped ('a//b/' = components a, b). namei.c:703-707
- informationLength = sum of 4 + L_CI. Examples: `/a/b` = 16 bytes; `../a/./b` = 20. namei.c:711
- **Never expands**: capacity is bs - 176/216 - L_EA in-ICB (table above without any parent FID: 336/296 at 512, 1872/1832 at 2048, 3920/3880 at 4096), bs for a block link; over -> `-ENAMETOOLONG` (also for a component whose 4+L_CI crosses the capacity). Exactly capacity fits. namei.c:646, :662-663, :692-694
- Non-in-ICB (`noadinicb`): one block, zeroed, one AD; its length is bs, then trimmed to informationLength (unchanged if equal). In-ICB L_AD = informationLength. namei.c:604-642, :711-715; truncate.c:63 udf_truncate_tail_extent
- Reading such a link back refuses informationLength > bs. symlink.c:110-113. st_size reported is the decoded path length, not informationLength. symlink.c:136-165

## device nodes (udf_mknod) and the Device Specification EA
- `old_valid_dev` (major, minor < 256), else `-EINVAL`. namei.c:411-412
- FIFO (type 9) and socket (10): no EA, informationLength 0, L_EA 0, L_AD 0.
- Block (6) and char (7): at first inode write, if no EA of type 12 subtype 1 exists, one is added and on **every** write the regid, major and minor are rewritten. inode.c:1815-1838; misc.c:27-126
- Layout for a new node (L_EA = 80 = 24 + 56, L_AD 0, informationLength 0), EA space starting at FE+176 (EFE+216):

| EA offset | size | field | value |
|---|---|---|---|
| 0 | 16 | tag, id 262 | serial = FSD serial, location = ICB block, CRC length 8 |
| 16 / 20 | 4 / 4 | impAttrLocation / appAttrLocation | 0xFFFFFFFF (not advanced, no region of those classes) |
| 24 | 4 | attrType | 12 |
| 28 | 1 (+3 reserved, zero) | attrSubtype | 1 |
| 32 | 4 | attrLength | 56 |
| 36 | 4 | impUseLength | 32 |
| 40 / 44 | 4 / 4 | major / minor | |
| 48 | 32 | regid | flags 0, ident `*Linux UDFFS`, suffix 04 05 then zeros |

- EFE: FE offsets 240 (attrType), 256 (major), 264 (regid); FE form: 200, 216, 224. descCRCLength = fixed - 16 + 80 (240 FE: 160+80; 280 EFE: 200+80).
- UDF-VAL-EA-006's build text quotes L_EA 48; the source gives 80 for a freshly made node (attrLength is deviceSpec + regid = 56). namei.c:418; inode.c:1821-1829

## extended attributes and streams: what is written, kept, moved, dropped
- **Writes:** only the EA header descriptor and Device Specification EA above. No File Times, FreeEASpace, implementation-use, application-use or other EAs; no xattr interface (no xattr handlers in fs/udf), so user xattrs cannot be set (errno unobserved). misc.c:27; grep of fs/udf
- **Keeps:** every byte of the EA space of an existing FE/EFE, verbatim, including unknown types, since i_data is read whole and written back. inode.c:1456-1475, :1847-1870. The EA header and its CRC are only rewritten when an attribute is added.
- **Moves:** when an attribute is added, allocation descriptors (and in-ICB data) slide up by its size; if type < 2048 existing implementation and application regions slide too (impAttrLocation/appAttrLocation updated), type 2048-65535 slides only application. Only the device EA (type 12) is ever added. misc.c:52-114. If free space (bs - fixed - L_EA - L_AD) is too small, udf_add_extendedattr returns NULL and the caller dereferences it (unobserved; unreachable for Linux-made device nodes). inode.c:1820-1830
- **Refuses to add** if an existing EA header has wrong tagIdent or tagLocation (returns NULL, same path). misc.c:55-61
- **Drops:** extendedAttrICB (external EA file) on any rewrite, above.
- In-ICB data expansion (files) preserves the EA space and zeroes only the data after it. inode.c:402-470
- **Streams:** Linux creates no stream directory and no streams. For an EFE that already has one it keeps the location, but writes streamDirectoryICB.extLength = bs (extent type bits and impUse of the old long_ad lost), and objectSize = i_size + (old objectSize - old informationLength, or 0). inode.c:1573-1580, :1871-1882. An FE (261) has no streams. System stream directory (LVD/FSD): not written.
- Deleting a file with a stream directory frees only its data and ICB; the stream directory and stream ICBs stay allocated (leak). inode.c:134-171

## file data writes used by catalog builds (outside this area; short form)
- In-ICB while bs >= fixed + L_EA + offset + count: exactly full (bs - 176 - L_EA for FE) stays in-ICB; one more byte expands to short_ad/long_ad. file.c:101-110; inode.c:402-470
- Truncate up in-ICB: stays while bs >= fixed + L_EA + newsize, else expands, then the hole is extended. inode.c:1280-1315
- Holes are not-recorded-not-allocated extents (type 2, location 0, at most 2^30 - bs each). inode.c:518-610
- Regular files are preallocated by 8 blocks as type 1 (recorded-not-allocated flag 0x40000000) extents, discarded and the tail trimmed to i_size at the last writer close (and when writing past the extents). inode.c:1021-1100; file.c:175-190; udfdecl.h:19
- AED added when the next AD would leave no room for two (`offset + 2*adsize > bs`); long_ad impUse written zero; in strict mode previousAllocExtLocation is 0, and with revision < 0x0201 the AED CRC covers only its 24-byte header (CRC length 8), else header + descriptors. inode.c:1996-2060, :2112-2118, :2144-2155, :2183-2188, :2195-2199

## who relies on what (catalog builds with the linux writer)
- FID cases (UDF-FID-*): mkdir/create placement, padding, straddle, reuse, delete (strict vs `nostrict`), parent FID, hard link. UDF-VAL-DIR-004 reuse needs equal padded length, above. UDF-VAL-DIR-008/050 thresholds as the tables; UDF-VAL-DIR-004 with `nostrict` keeps the icb.
- NAME cases: encoding and length rules. SYMLINK cases: components and capacity. FTYPE-007/008/010/011/013/018, EA-012..017, EA-024..026, EA-066: device EA, types, directory in-ICB.
- AD-*, FE-*, PERM-*, UNIQUE-*, VDS/SPACE builds: FE rewrite, permissions, unique IDs, data-write section; space-table/bitmap, volume, partition and VAT writes are in the space, volume and partition traces and not repeated.
- Edit bases that depend on FE contents after a Linux rewrite (flags zeroed, extendedAttrICB dropped, streamDirectoryICB.extLength) must apply their edits after the last Linux write.

## unobserved
- errno user space sees for EA/xattr calls and for the NULL-EA path; behaviour of the in-ICB directory expansion with L_EA > 0.
- Which physical block udf_new_block returns (allocator order), hence exact block numbers and whether a directory's appended block is contiguous.
- Whether freed FE blocks keep their bytes after reuse.
- Timestamp values and timezone of the running machine.
