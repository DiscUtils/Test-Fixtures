# Trace: linux v7.3 fs/udf, area volume (reader)

Pointers are `linux:fs/udf/<file>:<line> <symbol>` (tag v7.3). ro = `sb_rdonly`; RW_INCOMPAT = `UDF_FLAG_RW_INCOMPAT` (mounts read-only only; an rw request gets -EACCES where a branch says so). Constants: VSD_FIRST_SECTOR_OFFSET 32768, VSD_MAX_SECTOR_OFFSET 0x800000, UDF_MAX_TD_NESTING 64, UDF_MAX_LVID_NESTING 1000 (super.c:72-82); UDF_MAX_READ_VERSION 0x0260, UDF_MAX_WRITE_VERSION 0x0201 (udf_sb.h:13-14); VSD ids ecma_167.h:111-119.

## check: mount entry and block size loop (udf_fill_super)
- `udf_fill_super` (super.c:2172). Session: `uopt->session == 0xFFFFFFFF` (default, super.c:267) -> `udf_get_last_session` (lowlevel.c:24; no cdrom device -> 0; xa_flag set -> multisession LBA); else the `session=` value (super.c:2203-2206).
- `bs=` given (BLOCKSIZE_SET): one `udf_load_vrs` pass, any failure ends the mount (2217-2218). `bs` other than 512/1024/2048/4096 -> -EINVAL at option parse (super.c:537-543).
- No `bs=`: start at `bdev_logical_block_size`, loop while blocksize <= 4096, doubling on any negative result (super.c:2220-2240). -EACCES stops the loop and is propagated (2234-2235). On a failed pass the LVID buffer is dropped (2228-2229); partition-map freeing on every failing branch is unobserved.
- Loop exhausted with -EAGAIN: "No partition found (1)", -EINVAL (2242-2247). Other negative result: returned as is, mount fails.
- After success: LVID present -> revision gates (see "check: revision gates"); `s_partitions == 0` -> -EINVAL "No partition found (2)" (2286-2290); root partition READ_ONLY flag: rw -> -EACCES, ro -> RW_INCOMPAT (2292-2299); `udf_find_fileset` fail -> "No fileset found" (2301-2305); rw mount calls `udf_open_lvid` before reading the root inode (2315-2318); root `udf_iget` error -> mount fails, LVID closed again (2323-2328, 2342-2347).

## check: VRS scan (udf_check_vsd, identify_vsd, novrs)
- `udf_load_vrs` (super.c:2016): `sb_set_blocksize` fails -> "Bad block size", -EINVAL (2023-2027). `s_last_block = uopt->lastblock` (2028). With UDF_FLAG_NOVRS (`novrs` option, super.c:534-536) the VRS check and `udf_get_last_block` are both skipped (2029-2045), so with `novrs` and no `lastblock=`, `s_last_block` stays 0.
- Without novrs: `udf_check_vsd` result 0 -> "No VRS found", -EINVAL (2031-2036); -1 -> debug only, "open disc", continue (2037-2040); `s_last_block == 0` -> `udf_get_last_block` (2041-2042; lowlevel.c:44: cdrom last-written, else device blocks - 1; 0 if device size overflows udf_pblk_t, lowlevel.c:54-61).
- `udf_check_vsd` (super.c:740-806): start offset 32768 + `s_session << blocksize_bits` (743-757). `sectorsize = max(blocksize, sizeof(volStructDesc))` (751-754); step per iteration is sectorsize. Reads block `sector >> bits`; loop stops at the first nonzero `identify_vsd` result (NSR or end, including -1) or at `sector >= 0x800000` (772). A read failure (`!bh`) breaks (775-776).
- `identify_vsd` (691-732): CD001 (any structType): 0 (continue); BEA01: 0; BOOT2: 0; CDW02: 0; NSR02 and NSR03: 1 (found); anything else (TEA01 or any invalid ident, including a zero sector): -1 (end). Only the 5-byte stdIdent is compared; structType and version are not checked. NSR02 and NSR03 are treated alike.
- Blocksize 4096 special case: after a result 0 for `vsd`, `identify_vsd(vsd + 1)` is also tried (a VRS with 2048-byte separation, as written by Win10); a result < 0 there is turned to 0, a result 1 counts as NSR found (791-796). Only for blocksize 4096.
- Return: nsr > 0 -> 1; `!bh` with the failure at the first sector -> -1; else 0 (800-805). A TEA01 or invalid ident gives nsr = -1 with bh set, so the result is 0 -> "No VRS found", -EINVAL. BEA01 is not required: an NSR as the first descriptor is accepted. A BEA01 followed by TEA01/garbage without NSR -> 0.
- The VRS is searched only from 32768 (+ session offset); no other position.
- With `novrs`, a volume with no VRS mounts if the anchor is found.

## check: anchor search (udf_scan_anchors, udf_check_anchor_block, lastblock, session, anchor=)
- `udf_load_vrs` stores `s_anchor = uopt->anchor` (super.c:2048; `anchor=` parse 610-612; 0 = not set) and calls `udf_scan_anchors` (2049). Failure < 0: warn "No anchor found" only for -EAGAIN (2050-2053).
- `udf_check_anchor_block` (1921-1938): `udf_read_tagged(block, block)` fails -> -EAGAIN; ident != AVDP -> -EAGAIN; else `udf_load_sequence` and its result (maybe < 0, which stops the search).
- `udf_scan_anchors` (1946-2007) order: (1) `s_anchor` if non-zero; a result other than -EAGAIN is returned (1956-1960). (2) `s_session + 256` (1968-1970). (3) candidates from `*lastblock` = L: L, L-1 (L>=1), L+1, L-2 (L>=2), L-150 (L>=150), L-152 (L>=152) (1975-1984). Candidates >= `sb_bdev_nr_blocks` are skipped (1987-1988); else it tries the candidate, then, if the candidate >= 256, candidate-256 (1989-2002). On success `*lastblock` = the candidate (1991-1992, 1999-2000). (4) finally `s_session + 512` (2006). All -EAGAIN -> -EAGAIN.
- 256 and 512 are relative to the session; last-block candidates are absolute.
- A non-EAGAIN failure (for example -EIO from a bad LVD) at any anchor ends the whole search: no later anchor is tried. A second anchor is used only after -EAGAIN (bad tag, unreadable, or both VDS sequences without PVD).
- `lastblock=` (605-609) is used only when non-zero (`!s_last_block` test, 2041).

## check: volume descriptor sequence selection (udf_load_sequence)
- `udf_load_sequence` (1877-1912): main extent start = `mainVolDescSeqExt.extLocation`, end = start + (extLength >> blocksize_bits) - 1 (1887-1890); reserve likewise (1893-1896). A zero-length extent gives end = start-1: the loop body never runs, then PVD not found -> -EAGAIN.
- Main processed first; any result other than -EAGAIN (success or hard error) is final (1900-1902). Reserve is tried only after -EAGAIN from main, partitions freed first (1903-1904). Reserve result < 0: partitions freed; -EAGAIN becomes -EIO (1905-1910).
- -EAGAIN arises from: no PVD in the sequence (1843-1847); `udf_load_pvoldesc` tag read failure (905-909); LVD tag read failure (1461-1463); PD tag read failure (1306-1308).
- Hard errors (no fall-back to reserve): PVD block ident not PVD -> -EIO (911-914); LVD errors (-EIO, -EACCES); PD errors; too many VDPs -> -EIO (1796-1803).
- Missing LVD: not an error here (1852 loads only if found); the volume then has no partitions -> "No partition found (2)". Missing PD: same outcome.

## check: VDS processing (udf_process_sequence)
- `udf_process_sequence` (1757-1870). Scan loop (1786-1838): runs while `block <= lastblock` and not done; `udf_read_tagged(block, block)` failure (bad location, checksum, version, CRC or read error) breaks the scan silently (1787-1789); descriptors found before it are still used.
- Per descriptor: VDP: `++indirections > 64` -> -EIO (1796-1803); else block = `nextVolDescSeqExt.extLocation`, lastblock = block + (extLength >> bits) - 1 (1805-1812). PVD, IUVD, LVD, USD, PD: the record keeps the highest `volDescSeqNum`; `vdsn >= curr->volDescSeqNum` replaces, so on equal numbers the later one wins (1828-1831). PDs are keyed by `partitionNumber` (handle_partition_descriptor 1699-1727). TD: done (1833-1835). Other idents ignored.
- Record initial `volDescSeqNum` 0 and `block` 0: a descriptor at block 0 cannot count as present (1843, 1852).
- After the scan (1843-1865): no PVD -> "Primary Volume Descriptor not found!" -EAGAIN; `udf_load_pvoldesc` (<0 aborts); LVD loaded if present; then each prevailing PD in order of first appearance -> `udf_load_partdesc` (1861-1865). IUVD and USD are recorded but never loaded here.
- No TD before the extent end, or a failing tag: no error.

## check: PVD (udf_load_pvoldesc)
- super.c:892-949. Tag fails -> -EAGAIN; ident != PVD -> -EIO (905-914). `volIdent` conversion failure (`udf_dstrCS0toChar`) -> "InvalidName", warn only (925-930). `volSetIdent` conversion failure -> ignored, returns 0 (935-939). No check of volume sequence number, interchange level, charset sets or `primaryVolDescNum`.

## check: LVD (udf_load_logicalvol), volume-level checks
- Partition maps are in the linux-partition trace. Here: `mapTableLength > blocksize - sizeof(LVD)` -> -EIO (super.c:1466-1473); domain identifier -> `udf_verify_domain_identifier`, nonzero (-EACCES) returned (1475-1478); `numPartitionMaps` bound -> -EIO (1480-1487). The LVD `logicalBlockSize` is not compared with the device blocksize in the lines read (1448-1611 only partly read; the remainder is unobserved).
- `BUG_ON(ident != TAG_IDENT_LVD)` (1464).

## check: domain identifier (udf_verify_domain_identifier)
- super.c:808-838, called for the LVD (1475) and FSD (845). Order: ident prefix (`*OSTA UDF Compliant`, osta_udf.h:59) mismatch -> warn, force_ro; regid `flags & ENTITYID_FLAGS_DIRTY (0x01)` (ecma_167.h:98) -> force_ro; suffix `domainFlags` bit 0 (hard) or bit 1 (soft write protect) (osta_udf.h:79-80) -> force_ro. force_ro: rw mount -> -EACCES; ro -> RW_INCOMPAT, return 0 (833-837). The UDF revision in the domain suffix is not checked.
- A failure from the FSD check returns through `udf_find_fileset` -> "No fileset found", mount fails (845-848; 2301-2305).

## check: file set descriptor location (udf_find_fileset)
- super.c:857-884. Location 0xFFFFFFFF/0xFFFF -> -EINVAL. `udf_read_ptagged` failure -> -EIO; ident != FSD -> -EINVAL; sets `s_partition` to the location's partition ref; loads the fileset (rootDirectoryICB, serial number from FSD tag) (865-883). Only the first FSD is read; no search through further FSDs or `nextExtent` in this function.

## check: revision gates (udf_fill_super)
- Runs only when `s_lvid_bh` exists (super.c:2252). `udf_sb_lvidiu` NULL -> -EINVAL (2258-2261). `lvidiu` is at LVID + sizeof(LVID) + 8*numOfPartitions bytes (super.c:109-123).
- `minUDFReadRev > 0x0260` -> -EINVAL, mount refused even ro (2264-2269). `minUDFWriteRev > 0x0201`: rw -> -EACCES, ro -> RW_INCOMPAT (2270-2276). `s_udfrev = minUDFWriteRev` (2278). Read rev >= 0x0200 sets USE_EXTENDED_FE and USE_STREAMS (2280-2283; udf_sb.h:17-19).
- `maxUDFWriteRev` is not checked at mount. Without an LVID no revision check at all.

## check: LVID reading (udf_load_logicalvolint, udf_lvid_valid)
- Called from the LVD load if `integritySeqExt.extLength != 0` (super.c:1594-1595).
- `udf_load_logicalvolint` (1630-1679): up to 1000 rounds (1638). Per round: walk the extent from `extLocation` while `extLength > 0` and the tag reads; each LVID block replaces `final_bh`, `extLength -= blocksize`, `extLocation++`; another ident or a tag failure ends the walk (1640-1653). No LVID found -> return, previous `s_lvid_bh` kept (1655-1656). `final_bh` is the LAST valid LVID of the extent (no sequence compare).
- `udf_lvid_valid` (1613-1625): invalid if `numOfPartitions >= blocksize`, `lengthOfImpUse >= blocksize`, or `sizeof(LVID) + impuse + 8*parts > blocksize`. Invalid -> warn "Corrupted LVID", not stored, but `nextIntegrityExt` is still followed (1659-1672). Valid -> replaces `s_lvid_bh` (1659-1661).
- `nextIntegrityExt.extLength == 0` ends the chain (1669-1670). More than 1000 rounds -> warn, `s_lvid_bh` released and NULL (1675-1678); this cap is the only loop protection.
- No valid LVID: ro -> RW_INCOMPAT; rw -> -EACCES (1598-1607).
- `integrityType` (open/close) is not consulted at mount except in `udf_open_lvid`; an open LVID does not force read-only. `numOfPartitions` against the LVD map count is not compared. Free space table use in statfs (around super.c:2435): unobserved.

## check: LVID open and close (udf_open_lvid, udf_close_lvid, udf_sync_fs, udf_reconfigure)
- `udf_open_lvid` (super.c:2081-2109): no LVID bh or no lvidiu -> nothing. Sets implementation-use identSuffix[0..1] = UDF_OS_CLASS_UNIX, UDF_OS_ID_LINUX (2096-2097; constant values unobserved). `integrityType == CLOSE (1)` -> OPEN (0); any other value -> UDF_FLAG_INCONSISTENT set, type left as is (2098-2101). `udf_finalize_lvid` (2069-2079): recording time = now, `descCRC` recomputed over `descCRCLength`, `tagChecksum` recomputed. Buffer dirtied and `sync_dirty_buffer` at once (2104-2108). Called on rw mount (2315-2318) and on remount ro -> rw (`udf_reconfigure` 677-680).
- `udf_close_lvid` (2111-2143): sets OS suffix; `maxUDFWriteRev` raised to 0x0201 if lower (2128-2129); `minUDFReadRev` and `minUDFWriteRev` raised to `s_udfrev` (the minUDFWriteRev read at mount, 0 without LVID) if lower (2130-2133); integrityType -> CLOSE unless UDF_FLAG_INCONSISTENT (2134-2135); finalize + sync. Called at umount if not ro (`udf_put_super` 2395-2396), on remount rw -> ro (678), and on mount error after open (2345-2346).
- A volume found with integrityType not CLOSE stays not-closed after an rw mount/umount cycle, with new CRC and time.
- A read-only mount never writes the LVID.
- `udf_sync_fs` (2404-): `s_lvid_dirty` -> `udf_finalize_lvid` (2409-2414; rest unobserved). `lvid_get_unique_id` bumps the unique ID and skips a zero low 32 bits by adding 16 (2163-2164).
- `udf_reconfigure` (652-684): rw remount of an RW_INCOMPAT volume -> -EACCES (660-661).

## check: descriptor tag checks (udf_read_tagged)
- misc.c:188-249. All failures return NULL, callers treat that as a read failure. Order:
  1. `block == 0xFFFFFFFF` -> NULL, no message (196-197).
  2. `sb_bread` fails -> error "read failed" (199-204); a block beyond the device end fails here.
  3. `tagLocation != location` -> debug only, NULL (210-214). `location` is the logical block number given by the caller (for volume-level reads equal to the absolute block).
  4. tag checksum (`udf_tag_checksum`) mismatch -> error, NULL (216-222). `*ident` is set before the checks (208), but callers get NULL.
  5. `descVersion` not 2 and not 3 -> error, NULL (224-230).
  6. `descCRCLength + 16 > blocksize` -> error, NULL (233-237).
  7. `descCRC` != CRC-ITU-T (init 0) over the bytes after the 16-byte tag, `descCRCLength` long -> debug only, NULL (238-245). CRC length 0 with descCRC 0 passes.
- The tag serial number is not checked. `udf_read_ptagged` (misc.c:251-257) passes the translated physical block and the logical block number as location.
- The same function validates AVDP, VDS descriptors, LVID, FSD and partition-level descriptors.

## check: volume mount options with no or ignored effect
- `volume=`, `partition=`, `fileset=`, `rootdir=` parse and are ignored (super.c:613-618). `session=` and `lastblock=` set their flags only when not a remount (600-609).
- `nostrict` clears UDF_FLAG_STRICT (597-599); its effects are in inode.c, namei.c, truncate.c (not the volume area; unobserved).

## unobserved
- `udf_sb_alloc_partition_maps`, `udf_sb_free_partitions` internals; `sb_bread` limits beyond `sb_bdev_nr_blocks`; cdrom helpers; the Win10 4096 VRS case checks only `vsd + 1` (offset 2048 within the sector).
