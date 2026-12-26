# Trace: linux v7.3 fs/udf, area partition (reader)

Pointers are `linux:fs/udf/<file>:<line> <symbol>` (tag v7.3). Abbreviations: ro = read-only mount (`sb_rdonly`); RW_INCOMPAT = `UDF_FLAG_RW_INCOMPAT` (the volume mounts only read-only; a read-write mount request is refused with -EACCES where a branch says so).

## check: partition map loading (udf_load_logicalvol)
- Entry: `udf_fill_super` -> `udf_load_vrs` -> VDS processing -> `udf_load_logicalvol` (super.c:1448). Tag read fails: -EAGAIN, try the next sequence (super.c:1461-1463).
- `mapTableLength > blocksize - sizeof(LVD)`: -EIO, open fails (super.c:1467-1473).
- Domain identifier of the LVD checked by `udf_verify_domain_identifier` (super.c:808): ident prefix not UDF_ID_COMPLIANT, ident flags DIRTY, or domain flags hard/soft write protect: ro mount gets RW_INCOMPAT, rw mount -EACCES (super.c:813-837). Same check on the FSD (super.c:845).
- `numPartitionMaps > mapTableLength / sizeof(genericPartitionMap1)`: -EIO (super.c:1481-1487). The size value of `genericPartitionMap1` is unobserved (header not read).
- Per map (loop stops at `offset >= table_len`, step `partitionMapLength`; super.c:1492-1494): type 1 -> UDF_TYPE1_MAP15, volSeqNum, partitionNum, `s_partition_func = NULL` (super.c:1499-1505). Type 2: identifier compared by `strncmp` with UDF_ID_VIRTUAL, UDF_ID_SPARABLE, UDF_ID_METADATA (super.c:1509-1534). Unknown type-2 identifier: `continue`, so the map stays zeroed (type 0, no function) and volSeqNum/partitionNum are not set (super.c:1574-1578). A map type other than 1 or 2 is silently left zeroed (no else branch, super.c:1499-1581).
- Virtual map: identifier suffix (first le16) `< 0x0200` -> UDF_VIRTUAL_MAP15 / `udf_get_pblock_virt15`, else UDF_VIRTUAL_MAP20 / `udf_get_pblock_virt20` (super.c:1511-1524).
- Metadata map: copies metadataFileLoc, metadataMirrorFileLoc, metadataBitmapFileLoc, allocUnitSize, alignUnitSize; flags bit 0 -> MF_DUPLICATE_MD (super.c:1543-1557). MF_DUPLICATE_MD is not tested in partition.c; other uses unobserved.
- Fileset location is taken from `logicalVolContentsUse` (long_ad) (super.c:1586-1593). Integrity sequence loaded if `integritySeqExt.extLength` is non-zero (super.c:1594-1595). No valid LVID: ro -> RW_INCOMPAT; rw -> -EACCES "Damaged or missing LVID" (super.c:1598-1606).
- Which map the volume uses: `s_partition` = partitionReferenceNum of the FSD location (`udf_find_fileset`, super.c:880). FSD location 0xFFFFFFFF / 0xFFFF -> -EINVAL "No fileset found" (super.c:865-867, 2301-2305). Statfs and bitmap code use `s_partition` (super.c:2438, balloc.c:41).
- No maps (`s_partitions == 0`): -EINVAL "No partition found (2)" (super.c:2286-2290).

## check: partition descriptor to map binding (udf_load_partdesc)
- Tag read fails -> -EAGAIN (super.c:1306-1308); not a PD -> ignored, returns 0 (super.c:1309-1312).
- First pass finds a map with `s_partition_num == partitionNumber` of type TYPE1 or SPARABLE (super.c:1318-1326). None: PD ignored, returns 0 (super.c:1328-1333). The partition number is matched, not the map index.
- `udf_fill_partdesc_info` runs for that map (super.c:1335). Second pass finds a map with the same partition number of type VIRTUAL15/20 or METADATA25 (super.c:1345-1353); none: done (super.c:1355-1358). Otherwise it fills that map from the same PD (super.c:1360).
- Metadata: `udf_load_metadata_files(sb, i, type1_idx)`; error -> "error loading MetaData partition map" and open fails (super.c:1364-1370).
- Virtual: rw mount -> -EACCES; ro -> RW_INCOMPAT, then `udf_load_vat` (super.c:1371-1385).
- A virtual or metadata map whose partitionNum matches no type 1 or sparable map is never bound to a PD (its root and length stay 0). Behaviour on later access: unobserved.

## check: partition descriptor fields (udf_fill_partdesc_info, check_partition_desc)
- `partitionStartingLocation + partitionLength` overflowing u32 -> -EFSCORRUPTED, open fails (super.c:1120-1127).
- accessType sets `s_partition_flags` for READ_ONLY, WRITE_ONCE, REWRITABLE, OVERWRITABLE (super.c:1129-1136). Constant values: unobserved.
- `check_partition_desc` (super.c:1060): accessType READ_ONLY, WRITE_ONCE or NONE -> force_ro (1067-1072). partitionContents ident neither NSR02 nor NSR03 -> force_ro (1075-1077). No unallocSpaceTable/Bitmap/freedSpaceTable/Bitmap (all `extLength` zero) -> force_ro (1086-1087). Freed table or bitmap present -> force_ro (1090-1091). Unalloc table and bitmap both -> force_ro (1093-1094). Map type VIRTUAL15/20 or METADATA25 -> force_ro (1096-1099). force_ro: rw -> -EACCES, ro -> RW_INCOMPAT (1102-1106).
- With RW_INCOMPAT already set, allocation info is not loaded (super.c:1151-1152). Otherwise: unallocSpaceTable -> `udf_iget_special` at (extPosition, map index); error returned, open fails (super.c:1155-1170). unallocSpaceBitmap -> bitmap allocated; `partitionLength + (sizeof(spaceBitmapDesc)<<3)` overflow -> -EFSCORRUPTED (super.c:1175-1190).
- Root partition flag READ_ONLY on `s_partmaps[s_partition]`: rw -> -EACCES, ro -> RW_INCOMPAT (super.c:2292-2299).
- Revision gates in `udf_fill_super`: LVID `minUDFReadRev > 0x0260` -> -EINVAL, open refused. `minUDFWriteRev > 0x0201` -> rw -EACCES, ro RW_INCOMPAT (super.c:2262-2276; udf_sb.h:13-14). Read rev at or above UDF_VERS_USE_EXTENDED_FE / USE_STREAMS sets flags (super.c:2280-2283; constants unobserved).
- Remount rw of an RW_INCOMPAT volume is refused (super.c:660 `udf_reconfigure`; surrounding lines not read).

## check: block translation (udf_get_pblock, udf_get_lb_pblock)
- `udf_get_pblock` (partition.c:25-40): `partition >= s_partitions` -> 0xFFFFFFFF; map with `s_partition_func` -> that function; else `s_partition_root + block + offset`. A type 1 map has no function and no bound check of block against partition length.
- `udf_get_lb_pblock` wraps it with an lb_addr (udfdecl.h:214-217). Callers' handling of 0xFFFFFFFF (inode.c:372, 827, 937; misc.c:255; directory.c:139): unobserved.
- Which map an address uses is its `partitionReferenceNum` (long_ad, FSD, ICB location); short_ad uses the inode's own partition (caller code not read, unobserved).

## check: sparable partition map and sparing tables (udf_load_sparable_map, udf_get_pblock_spar15)
- `udf_load_sparable_map` (super.c:1393-1446): `packetLength` not a power of 2 (zero included) -> -EIO, open fails (1406-1411). `numSparingTables > 4` -> -EIO (1412-1417). `sizeSparingTable > blocksize` -> -EIO (1418-1423).
- For each of `numSparingTables` locations: `udf_read_tagged(sb, loc, loc)` fails -> table skipped silently. Tag ident != 0, or `sparingIdent.ident` not starting with UDF_ID_SPARING, or `reallocationTableLen` entries overflowing a block -> table skipped (1425-1440). Surviving tables go in `s_spar_map[i]` (1442). The table is not checked against `sizeSparingTable`. Zero usable tables: open still succeeds and mapping falls back to identity (partition.c:129-144).
- `s_partition_func = udf_get_pblock_spar15` (1444). No read-only downgrade for sparable maps in partition code (`check_partition_desc` has no sparable clause).
- Lookup (partition.c:107-145): `packet = (block + offset) & ~(packetLen-1)`; only the FIRST non-null table (index 0..3) is used (121-127). Entries are walked from 0 to `reallocationTableLen`, assuming ascending order: `origLocation >= 0xFFFFFFF0` -> stop (133-134); `== packet` -> `mappedLocation + ((block+offset) & (packetLen-1))` (135-138); `> packet` -> stop (139-140). No match -> `s_partition_root + block + offset`. The mapped location is NOT added to the partition root (absolute sector). `origLocation` is compared with the partition-relative packet.
- A second sparing table is never consulted for reading if the first loaded but has bad content.
- Relocation on write (`udf_relocate_blocks`, partition.c:147-273) uses 0xFFFFFFFF as the free-entry marker (186, 227); write path only, rw mount.

## check: virtual partition and VAT (udf_load_vat, udf_find_vat_block, udf_get_pblock_virt15)
- `udf_load_vat` (super.c:1224-1287). VAT inode search: `udf_find_vat_block` from `s_last_block` down to `s_last_block - 3`, bounded below by `s_partition_root` (1212-1221); ICB position = vat_block - partition_root in the type 1 map (`type1_index`). Not found and `s_last_block != device blocks - 1`: notice, retry from the device's last block (1234-1240). Still none -> -EIO, open fails (1241-1242). The first `udf_iget_special` success wins (`udf_iget_special` internals unobserved).
- Virtual 1.50 (VIRTUAL_MAP15): `s_start_offset = 0`; VAT inode size `< 36` -> -EFSCORRUPTED (1244-1250); `s_num_entries = (i_size - 36) >> 2` (1251-1252).
- Virtual 2.00 (VIRTUAL_MAP20): header read from block 0 of the VAT inode (or in-ICB data if `i_alloc_type == AD_IN_ICB`); read failure returns the error or -EFSCORRUPTED (1253-1268). `s_start_offset = lengthHeader`; `> i_size` -> -EFSCORRUPTED (1270-1279); `s_num_entries = (i_size - lengthHeader) >> 2` (1280-1283). Other VAT20 header fields are not read.
- Choice of 1.50 or 2.00 form is by the partition map identifier suffix (< 0x0200 -> 1.50), not by the VAT file (super.c:1514-1524).
- Lookup (partition.c:42-99): `block >= s_num_entries` -> 0xFFFFFFFF (58-62). In-ICB VAT: entry at `i_data + s_start_offset` (64-67). Otherwise `index = (blocksize - start_offset)/4` entries in VAT block 0, then blocks of `blocksize/4` entries (69-77). `udf_bread` failure -> 0xFFFFFFFF (79-84). `loc` = le32 entry (86). VAT inode's own `partitionReferenceNum == partition` (virtual map index) -> 0xFFFFFFFF "recursive" (90-94). Else `udf_get_pblock(loc, VAT inode's partition ref, offset)` (96). An unused entry 0xFFFFFFFF is passed on as a block number: result unobserved (32-bit wrap of root + block + offset).
- The VAT inode's partition ref is the type 1 map index (super.c:1211). Virtual maps force read-only (super.c:1096-1099, 1377-1381).
- Multi-extent VAT file (non-in-ICB): block reads go through `udf_bread` (inode.c, unobserved).

## check: metadata partition (udf_load_metadata_files, udf_find_metadata_inode_efe, udf_get_pblock_meta25)
- `udf_load_metadata_files` (super.c:975-1037): `s_phys_partition_ref = type1_index` (986). Main FE at `(s_meta_file_loc, phys ref)` via `udf_find_metadata_inode_efe` (992). That function (951-973): `udf_iget_special` error -> warn "metadata inode efe not found", error; allocation type not `ICBTAG_FLAG_AD_SHORT` -> warn, -EIO. Main failed -> tries the mirror at `s_mirror_file_loc` with the same checks; both failed -> error "Both metadata and mirror metadata inode efe can not found", open fails (994-1005). Main OK: `s_metadata_fe` set, mirror not loaded yet (1007-1008). Mirror used instead: `s_mirror_fe` set, `s_metadata_fe` NULL (1006).
- Bitmap file: loaded only if `s_bitmap_file_loc != 0xFFFFFFFF` (DCN-5102) (1016). Load failure: ro -> warn and continue; rw -> error and open fails (1023-1030). Bitmap content is not otherwise read in partition.c (balloc.c use unobserved). Metadata maps are forced RW_INCOMPAT (1096-1099), so whether the rw bitmap-error branch is reachable is unobserved.
- Whether the metadata FE is an extended FE (tag 266) is not checked in this function; only the allocation type (super.c:966). Other file-type checks: unobserved.
- Lookup (`udf_get_pblock_meta25`, partition.c:303-340): inode = main FE, else mirror FE; none -> 0xFFFFFFFF (316-319). `udf_try_read_meta` (275-301): `inode_bmap(inode, block)`; error, or extent type not recorded-and-allocated (`EXT_RECORDED_ALLOCATED`) -> 0xFFFFFFFF; else `udf_get_pblock(eloc.logicalBlockNum, phys partition ref, ext_offset + offset)` (288-297), so sparing of the physical partition applies to metadata blocks.
- Mirror fallback (322-337): result 0xFFFFFFFF and main FE loaded -> warn "error reading from METADATA, trying to read from MIRROR"; mirror loaded lazily once (`MF_MIRROR_FE_LOADED`), load errors -> NULL; no mirror -> 0xFFFFFFFF; else the read is retried from the mirror. The fallback happens per block access, not per mount. If the mirror was already the inode in use (main failed at mount), no further fallback.
- Mirror content is never compared with the main file. A damaged main file's extents or a hole (non-recorded extent) trigger the fallback.

## check: read-only downgrades (partition area)
- Domain identifier of LVD or FSD not compliant, dirty or write protected: super.c:808-837.
- accessType read-only, write-once, none, and the other forced cases of `check_partition_desc`: super.c:1060-1107.
- Virtual map present: super.c:1377-1381 (rw -> -EACCES).
- Metadata map present: super.c:1096-1099.
- Missing or damaged LVID: super.c:1598-1606.
- `minUDFWriteRev > 0x0201`: super.c:2270-2276.
- Root partition's read-only flag: super.c:2292-2299.
- A rw request on any of these fails the mount with -EACCES; a retry as ro is util-linux's, unobserved.
- Sparable partitions are not downgraded by partition code.

## check: partition numbers and indexes
- Maps are indexed by position in the LVD; a PD is matched by `partitionNumber` against the map's `partitionNum` (super.c:1322-1325); logical addresses use the map index as `partitionReferenceNum` (partition.c:30-35). Duplicate PDs for one number: each re-runs `udf_fill_partdesc_info` over the same map; which PD wins is decided in VDS processing (`handle_partition_descriptor`, super.c:1699, body unread): unobserved.

## unobserved
- Header values (UDF_ID_* strings, PD_ACCESS_TYPE_* numbers, struct sizes): udf_sb.h, ecma_167.h, osta_udf.h not read (except udf_sb.h:13-14).
- `udf_iget_special` / `udf_iget` internals (udfdecl.h:144, inode.c), file-type or tag checks on VAT, metadata and bitmap inodes, `inode_bmap`.
- `udf_read_tagged` (misc.c) tag checks (known only from rules.md section 7).
- Caller behaviour on 0xFFFFFFFF.
- Type 2 map with partitionMapLength 0 (loop does not advance `offset`; bounded by `i < s_partitions`).
- Bitmap and space table reading (balloc.c): `space` area.
