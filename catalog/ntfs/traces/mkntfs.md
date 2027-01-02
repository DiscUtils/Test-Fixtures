# Trace: ntfs-3g `mkntfs` and ntfs-3g / ntfsprogs as writers (tag 2026.12.17)

All pointers are `ntfs-3g:<path>:<line> <symbol>`. Nothing was run. `unobserved` marks what the code read does not settle. Byte values computed by hand from the code are marked (computed).

## mkntfs: options and parsing

- Option string `-c:CfFhH:IlL:np:qQs:S:TUvVz:`; a non-option is the device, a second one the sector count. `ntfsprogs/mkntfs.c:597 mkntfs_parse_options`
- `-f` and `-Q` both set quick format. Without it every cluster is written with zeroes first (`g_buf`, still empty). `mkntfs.c:660`, `mkntfs.c:4192 mkntfs_fill_device_with_zeroes`
- Numeric options start as -1 ("unset"). `mkntfs.c:577 mkntfs_init_options`
- `-C` enable compression, `-I` disable indexing, `-L` label (only once), `-U` volume object id, `-T` zero times, `-n` no writes, `-F` force, `-q`/`-v` log level. `mkntfs.c:647-730`

## mkntfs: guards

- Not a block device (an image file): refused unless `-F`. So both bases need `mkntfs -F -f ... <file>`. With `-F` and no sector count, the count comes from the file size / sector size. `mkntfs.c:3495 mkntfs_open_partition`
- Whole disk or mounted device: refused unless `-F`. same function
- Sector size: detected if unset, else 512; power of two, 256..4096. `mkntfs.c:3607 mkntfs_override_vol_params`
- The last sector (512 bytes' worth if sectors are smaller) is taken off the sector count for the backup boot sector. same
- Volume under 1 MiB refused. Partition start over 2^32-1, sectors per track or heads over 65535 refused when given. same
- Cluster size: power of two, >= sector size, <= 4096 × sector size, <= the maximum `NTFS_MAX_CLUSTER_SIZE`; cluster count must fit 32 bits. same
- `$LogFile` under 256 KiB refused; it is halved until it fits before the volume end. `mkntfs.c:4063 mkntfs_initialize_rl_logfile`
- Record or index block size larger than the page size: warning only. `mkntfs.c:3607`

## mkntfs:-c

- Default 4096 whatever the volume size, raised to the sector size; doubled while the cluster count would not fit 32 bits. `mkntfs.c:3607 mkntfs_override_vol_params`
- Over 4096: warning "Windows cannot use compression"; with `-C` it is an error without `-F`, and with `-F` compression is silently turned off. same

## mkntfs: record size and index block size

- MFT record 1024, raised to the sector size (so 4096 with `-s 4096`). Index block 4096, raised to the sector size. No option sets either. `mkntfs.c:3607`

## mkntfs:-s

- Sector size goes to the boot sector; it decides record and index block size as above. Update sequence stride stays 512: count = size/512 + 1. `libntfs-3g/mft.c:400 ntfs_mft_record_layout`
- 4096-byte record: update sequence array at 0x30, 9 entries, first attribute at 0x48 (computed). 1024-byte record: 3 entries, first attribute 0x38. `mft.c:400`

## mkntfs:-p, -H, -S

- Written to hidden sectors (0x1C), heads (0x1A), sectors per track (0x18). On a file the device queries fail and each is 0 with a warning. `mkntfs.c:3607`, `mkntfs.c:4421 mkntfs_create_root_structures`

## mkntfs:-z and --mft-zone-multiplier

- 1 = 12.5 %, 2 = 25 %, 3 = 37.5 %, 4 = 50 % of the clusters; unset or any other value = 12.5 % (no range check). `mkntfs.c:3972 mkntfs_initialize_rl_mft`
- Zone end = that share + `$MFT` LCN. Non-fixed allocations start at the zone end and scan upward; when exhausted they go back into the upper part of the zone, halving it. So it moves root security descriptor, root index block, `$AttrDef`, `$Bitmap`, `$SDS`, `$UpCase`. `mkntfs.c:1085 allocate_scattered_clusters`

## mkntfs:-L

- `$Volume` `$VOLUME_NAME` gets the UTF-16 label; over 128 characters fails. No label: resident attribute with value length 0. `mkntfs.c:2237 add_attr_vol_name`

## mkntfs:-I

- Only adds `FILE_ATTRIBUTE_NOT_CONTENT_INDEXED` to the root's `$STANDARD_INFORMATION`. `mkntfs.c:4421`

## mkntfs:-C

- Only adds `FILE_ATTRIBUTE_COMPRESSED` to the root's `$STANDARD_INFORMATION`. The root `$INDEX_ROOT` flags stay 0 and no mkntfs data is compressed (the insert functions refuse compression flags). `mkntfs.c:4421`, `mkntfs.c:1635 insert_non_resident_attr_in_mft_record`

## mkntfs:-T

- All times 0 and the volume GUID all zero. The serial number is still `random()`, seeded from the time (seeded with 0 under `-T`, computed). `mkntfs.c:776 mkntfs_time`, `mkntfs.c:5004 mkntfs_redirect`, `mkntfs.c:4421`

## mkntfs:-U

- `$Volume` gets a 16-byte `$OBJECT_ID` (name offset 0) and `$ObjId:$O` one entry for record 3. `mkntfs.c:4329 create_file_volume`, `mkntfs.c:3411 index_obj_id_insert`

## mkntfs: what it writes (version and common values)

- NTFS 3.1. `mkntfs.c:5004 mkntfs_redirect`
- Boot sector: `boot_array` (ntfsprogs/boot.c:38) in an 8192-byte buffer with: 0x0B bytes/sector, 0x0D sectors/cluster (over 128: `257 - ffs(n)`), 0x15 = 0xF8, 0x24 = 0x80, 0x26 = 0x80, 0x28 total sectors (volume sectors minus the backup), 0x30 `$MFT` LCN, 0x38 `$MFTMirr` LCN, 0x40 clusters per record (negative log2 when record < cluster), 0x44 clusters per index block, 0x48 random serial, 0x50 checksum 0. `mkntfs.c:4421`
- Backup boot sector: the first max(512, sector) bytes, at the last sector. If it cannot be written, `$Volume` gets the dirty flag. `mkntfs.c:4374 create_backup_boot_sector`, `mkntfs.c:4421`
- File records: update sequence number 2 on disk; `$MFTMirr` is made byte-identical (number decremented before its write). `libntfs-3g/mst.c:190 ntfs_mst_pre_write_fixup`, `mkntfs.c:5004`
- `$MFT` initially 27 records (at least one cluster). Records 0-15 and 24-26 are in use; 16-23 are formatted `FILE` records, not in use, sequence 16..23, record-number field 0, holding only a 72-byte `$STANDARD_INFORMATION` attribute. Sequence: record 0 is 1, records 1-15 equal the number, 24-26 are 1. `mkntfs.c:4421`
- `$STANDARD_INFORMATION` value 72 bytes (security id 0x100 on records 0,1,2,6,8,10; 0x101 on 9,11,24,25,26) or 48 bytes (all others, security id 0). `mkntfs.c:1933 add_attr_std_info`, `mkntfs.c:4421`
- `$FILE_NAME` uses name type 3 (Win32 and DOS). Sizes in it: allocated size if the unnamed data is non-resident, else data size rounded to 8. `mkntfs.c:3303 create_hardlink`
- `$AttrDef` is 2560 bytes (3.x table). `$UpCase` is 65536 entries (131072 bytes) with a resident `$UpCase:$Info` of 32 bytes (length, CRC64 of the table, zero versions). `mkntfs.c:172 UPCASEINFO`, `libntfs-3g/unistr.c:1396`
- `$Secure:$SDS` 0x400FC bytes: two descriptors (ids 0x100 at 0, 0x101 at 0x80, 0x7C bytes each) and a copy at 0x40000; `$SDH` and `$SII` are resident roots with two entries. `mkntfs.c:4421`, `ntfsprogs/sd.c:405 init_secure_sds`, `mkntfs.c:2853 initialize_secure`
- Root security descriptor 0x102C bytes (non-resident); `$Volume`, `$AttrDef`, `$Boot`, records 12-15 get a 0x64-byte one. `sd.c:22 init_system_file_sd`, `sd.c:171 init_root_sd`, `mkntfs.c:2143 add_attr_sd`
- `$Quota:$O` and `$Q` hold default entries; `$ObjId:$O` and `$Reparse:$R` are empty. `mkntfs.c:2931 initialize_quota`
- `$BadClus` has an empty resident unnamed `$DATA` and `$Bad`: one hole run of all clusters, data size = clusters × cluster size, initialized 0, flags 0 (no sparse flag), compression unit 0. `mkntfs.c:4167 mkntfs_initialize_rl_bad`, `mkntfs.c:1445 insert_positioned_attr_in_mft_record`
- `$LogFile` is filled with 0xFF. `mkntfs.c:880 mkntfs_logfile_write`
- `$Bitmap` has bits set for clusters past the volume end. `mkntfs.c:3903 mkntfs_initialize_bitmaps`

## base: mkntfs -f -c 4096 -s 512 on 16 MiB

Command for a file: `mkntfs -F -f -c 4096 -s 512 <16777216-byte file>`. All values computed from `mkntfs.c:3607`, `:3903`, `:3972`, `:4063`, `:4141`, `:4421`, `:1085`.

- File length 16777216 (unchanged). Volume sectors 32767; 4095 clusters. Backup boot sector at byte 16776704 (512 bytes).
- Boot sector: sectors/cluster 8, total 32767, `$MFT` LCN 4, `$MFTMirr` LCN 2047, record byte 0xF6 (1024), index byte 0x01, hidden/heads/sectors-per-track 0 (on a file).

| Object | Clusters | Byte offset | Data / allocated bytes |
|---|---|---|---|
| `$Boot` | 0-1 | 0 | 8192 / 8192 |
| `$MFT:$BITMAP` | 2 | 0x2000 | 8 / 4096 (FF FF 00 07 00 00 00 00) |
| `$MFT:$DATA` | 4-10 | 0x4000 | 27648 / 28672 (init 27648) |
| root `$SECURITY_DESCRIPTOR` | 515-516 | 0x203000 | 4140 / 8192 |
| root `$INDEX_ALLOCATION` | 517 | 0x205000 | 4096 / 4096 |
| `$AttrDef` | 518 | 0x206000 | 2560 / 4096 |
| `$Bitmap` | 519 | 0x207000 | 512 / 4096 |
| `$Secure:$SDS` | 520-584 | 0x208000 | 262396 / 266240 |
| `$UpCase` | 585-616 | 0x249000 | 131072 / 131072 |
| `$MFTMirr` (records 0-3) | 2047 | 0x7FF000 | 4096 / 4096 |
| `$LogFile` | 2048-2559 | 0x800000 | 2097152 / 2097152 |

- Cluster 3 and 11-514 are free.
- Record n is at byte 0x4000 + n × 0x400.
- Mapping pairs: `$MFT` `11 07 04 00`; `$MFTMirr` `21 01 FF 07 00`; `$LogFile` `22 00 02 00 08 00`; `$Boot` `11 02 00 00`; `$Bitmap` `21 01 07 02 00`; `$Bad` `02 FF 0F 00`.

## base: mkntfs -f -c 512 -s 512 on 16 MiB

Command for a file: `mkntfs -F -f -c 512 -s 512 <16777216-byte file>`. Same code as above.

- File length 16777216. 32767 clusters. Backup boot sector at 16776704.
- Boot sector: sectors/cluster 1, total 32767, `$MFT` LCN 32, `$MFTMirr` LCN 16383, record byte 2, index byte 8.

| Object | Clusters | Byte offset | Data / allocated bytes |
|---|---|---|---|
| `$Boot` | 0-15 | 0 | 8192 / 8192 |
| `$MFT:$BITMAP` | 16 | 0x2000 | 8 / 512 |
| `$MFT:$DATA` | 32-85 | 0x4000 | 27648 / 27648 |
| root `$SECURITY_DESCRIPTOR` | 4127-4135 | 0x203E00 | 4140 / 4608 |
| root `$INDEX_ALLOCATION` | 4136-4143 | 0x205000 | 4096 / 4096 |
| `$AttrDef` | 4144-4148 | 0x206000 | 2560 / 2560 |
| `$Bitmap` | 4149-4156 | 0x206A00 | 4096 / 4096 |
| `$Secure:$SDS` | 4157-4669 | 0x207A00 | 262396 / 262656 |
| `$UpCase` | 4670-4925 | 0x247C00 | 131072 / 131072 |
| `$MFTMirr` | 16383-16390 | 0x7FFE00 | 4096 / 4096 |
| `$LogFile` | 16391-20486 | 0x800E00 | 2097152 / 2097152 |

- Record n at byte 0x4000 + n × 0x400 (a record spans 2 clusters).
- Mapping pairs: `$MFT` `11 36 20 00`; `$MFTMirr` `21 08 FF 3F 00`; `$LogFile` `22 00 10 07 40 00`; `$Boot` `11 10 00 00`; `$Bitmap` `21 08 35 10 00`; `$Bad` `02 FF 7F 00`.

## base: records 0-15, 24-26 and root index (both bases)

Same attribute sizes in both bases. Each record: magic `FILE`, update sequence array at 0x30 (3 entries), first attribute 0x38, total 1024. Used size = 64 + sum of attribute lengths (computed). Attribute order is by type, then name. `mkntfs.c:1229 mkntfs_attr_find`, `:1635`, `:1825 insert_resident_attr_in_mft_record`. SI = `$STANDARD_INFORMATION`, FN = `$FILE_NAME`; the number is the attribute record length.

| Rec | Name | Flags | Used | Attributes |
|---|---|---|---|---|
| 0 | `$MFT` | 1 | 408 | SI 96, FN 104, $DATA nonres 72, $BITMAP nonres 72 |
| 1 | `$MFTMirr` | 1 | 344 | SI 96, FN 112, $DATA 72 |
| 2 | `$LogFile` | 1 | 344 | SI 96, FN 112, $DATA 72 |
| 3 | `$Volume` | 1 | 456 | SI 72, FN 104, $SD 128, $VOLUME_NAME 24 (empty), $VOLUME_INFORMATION 40 (3.1, flags 0), $DATA 24 (empty) |
| 4 | `$AttrDef` | 1 | 448 | SI 72, FN 112, $SD 128, $DATA nonres 72 |
| 5 | `.` | 3 | 512 | SI 72 (file attributes 0x26), FN 96, $SD nonres 72, $INDEX_ROOT:$I30 88, $INDEX_ALLOCATION:$I30 80, $BITMAP:$I30 40 (value 01 00 …) |
| 6 | `$Bitmap` | 1 | 336 | SI 96, FN 104, $DATA nonres 72 |
| 7 | `$Boot` | 1 | 440 | SI 72, FN 104, $SD 128, $DATA 72 |
| 8 | `$BadClus` | 1 | 376 | SI 96, FN 112, $DATA 24 (empty), $DATA:$Bad nonres 80 |
| 9 | `$Secure` | 9 | 680 | SI 96, FN 104, $DATA:$SDS 80, $INDEX_ROOT:$SDH 176, :$SII 160 |
| 10 | `$UpCase` | 1 | 408 | SI 96, FN 104, $DATA 72, $DATA:$Info 72 (resident) |
| 11 | `$Extend` | 3 | 640 | SI 96, FN 104, $INDEX_ROOT:$I30 376 (entries `$ObjId`, `$Quota`, `$Reparse`) |
| 12-15 | none | 1 | 288 | SI 72, $SD 128, $DATA 24 (empty); link count 0, no `$FILE_NAME` |
| 16-23 | none | 0 | 136 | SI 72 only |
| 24 | `$Extend\$Quota` | 0x0D | 624 | SI 96, FN 104, $INDEX_ROOT:$O 120, :$Q 240 |
| 25 | `$Extend\$ObjId` | 0x0D | 344 | SI 96, FN 104, $INDEX_ROOT:$O 80 |
| 26 | `$Extend\$Reparse` | 0x0D | 352 | SI 96, FN 112, $INDEX_ROOT:$R 80 |

- Link count 1 for every named record. Root `$FILE_NAME` parent is itself (5,5). `mkntfs.c:4421`
- Root index: `$INDEX_ROOT` is a large index with one end entry holding VCN 0 (value 56 bytes; clusters-per-block 1 at 4096, 8 at 512). `mkntfs.c:2447 upgrade_to_large_index`
- `INDX` block: update sequence array at 0x28 (9 entries), sequence number 3, first entry at 0x40, index length 1232, allocated 4072, leaf, VCN 0 (computed). `mkntfs.c:2447`, `mkntfs.c:4268 mkntfs_sync_index_record`
- Entries in collation order: `$AttrDef`(104), `$BadClus`(104), `$Bitmap`(96), `$Boot`(96), `$Extend`(96), `$LogFile`(104), `$MFT`(96), `$MFTMirr`(104), `$Secure`(96), `$UpCase`(96), `$Volume`(96), `.`(88), end(16). `mkntfs.c:3043 insert_file_link_in_dir_index`
- Checksums: only update sequence arrays and `$UpCase:$Info` CRC64; boot checksum 0.

## ntfs-3g: mount defaults that shape the writes

- Compression on by default (`DEFAULT_COMPRESSION 1`; mount options `compression`/`nocompression`). `include/ntfs-3g/param.h:54`, `src/ntfs-3g.c:4157`
- On Linux the stream interface defaults to xattr (`user.*`); `streams_interface=windows` allows `file:stream`. `src/ntfs-3g.c:4123`
- New user records start at number 64; `$MFT` is extended for them. `libntfs-3g/mft.c:537 RESERVED_MFT_RECORDS`, `mft.c:582`, `mft.c:1766`
- Names it creates are type 0 (POSIX), with no DOS name. `libntfs-3g/dir.c:1702`, `dir.c:2285 ntfs_link`

## ntfs-3g: compressed files [NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case, NTFS-VAL-COMPRESS-003, an unknown case, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-005, an unknown case, NTFS-VAL-COMPRESS-006, NTFS-VAL-COMPRESS-007, NTFS-VAL-COMPRESS-008, an unknown case, NTFS-VAL-COMPRESS-009, an unknown case; NTFS-CHK-COMPRESS-011..NTFS-INV-LZNT-005, NTFS-INV-LZNT-006]

- A new file or folder is compressed when its parent has `FILE_ATTR_COMPRESSED`, the version is 3.x, the mount has compression and the cluster is <= 4096. Existing files cannot be switched: `system.ntfs_attrib` accepts the compression bit on folders only. So set it on an empty folder (or use `mkntfs -C` for the root) and create files inside. `libntfs-3g/dir.c:1553`, `libntfs-3g/security.c:4519 ntfs_set_ntfs_attrib`, `include/ntfs-3g/param.h:58`
- A folder switched by xattr gets the flag on `$INDEX_ROOT:$I30`, and new folders inherit it; `mkntfs -C` does not set it on the root (NTFS-VAL-COMPRESS-008). `security.c:4519`, `libntfs-3g/attrib.c:4673`
- Compression unit 4 (16 clusters). `include/ntfs-3g/param.h:56`, `attrib.c:4348`
- A small file stays resident with flag 0x0001 (NTFS-VAL-COMPRESS-007). `attrib.c:4673 ntfs_attr_add`
- Per unit, chunks of 4096 are compressed; if the result does not save at least one cluster the unit is stored raw with all clusters (NTFS-VAL-COMPRESS-002). `libntfs-3g/compress.c:1155 ntfs_comp_set`
- A chunk that does not shrink is stored raw inside a compressed unit: header `FF 3F`, a short tail zero-padded to 4096 (NTFS-VAL-COMPRESS-004). `compress.c:420-445 ntfs_compress_block`
- An all-zero unit is stored as a hole (an unknown case). `compress.c:1155`
- Two zero bytes are appended after the chunks and the last cluster is zero-filled (NTFS-VAL-COMPRESS-005 end form). `compress.c:1207-1215`
- Exactly filling the clusters with no end header (an unknown case) is **not** produced: the two zero bytes are always added. `compress.c:1180-1215`. Needs a byte edit or another writer.
- Cluster under 4096: allowed down to a unit of at least 4096 bytes; chunks span clusters (NTFS-VAL-COMPRESS-006; base `-c 512`). `compress.c:824`
- Unit 0 on a compressed attribute (an unknown case) is not written (`attrib.c:4348`); flags 0x8001 (NTFS-VAL-COMPRESS-009) are not written, the sparse bit is added only when neither sparse nor compressed is set (`attrib.c:5861`). Byte edits.
- Runs spanning several units (NTFS-VAL-COMPRESS-003) depend on allocation; a split compressed run list (an unknown case) needs an attribute list (see below). Forcing exact run shapes: `unobserved`.
- LZNT invariants: create a compressed file this way, then byte-edit chunk headers, tokens, unit field or flags.

## ntfs-3g: sparse files and sizes [NTFS-VAL-DATA-003, an unknown case, NTFS-VAL-DATA-005, NTFS-VAL-DATA-008, NTFS-DATA-010]

- Writing or truncating past the end creates a hole; the attribute gets flag 0x8000, a compressed-size field (name and mapping pairs move 8 bytes) and compression unit 4. `attrib.c:5861-5900`, `attrib.c:6923 ntfs_attr_truncate`, `attrib.c:6574 ntfs_non_resident_attr_expand_i`
- NTFS-VAL-DATA-008 (unit 4 on a sparse, not compressed attribute) is therefore the default form; other values for larger clusters are not written.
- NTFS-VAL-DATA-005: the same with offsets above 4 GiB (the file is sparse).
- NTFS-DATA-010 (the NTFS 1.2 hole form) is not written; needs `windows-nt4`.

## ntfs-3g and ntfsprogs: runs and sizes [NTFS-VAL-DATA-001, NTFS-VAL-DATA-002, an unknown case, an unknown case, NTFS-VAL-DATA-004, an unknown case, NTFS-VAL-DATA-006, NTFS-VAL-INFO-004]

- NTFS-VAL-DATA-001: a small file stays resident. Mapping pairs are built with the fewest signed bytes for each field. `libntfs-3g/runlist.c:1295 ntfs_get_nr_significant_bytes`, `runlist.c:1495 ntfs_mapping_pairs_build`
- NTFS-VAL-DATA-002: the widths are only the minimal ones for the values; large widths need large volumes, over-wide fields need a byte edit.
- an unknown case: a backward run depends on free space layout (`attrib.c:6650` seeks from the last run); not forcible by an option. Byte edit of the base or a fragmented volume.
- an unknown case: LCN 0 runs exist in `$Boot` of every mkntfs base (`11 02 00 00`).
- NTFS-VAL-DATA-004: `ntfsfallocate` keeps the old initialized size while adding clusters (`ntfsprogs/ntfsfallocate.c:663-687`). It is not in `writers`; through the mount `unobserved`. Whether the clusters past it hold stale bytes: `unobserved`.
- an unknown case: allocated exceeds data size by cluster slack always; larger preallocation via `ntfsfallocate -n` (same pointer), or `ntfscp -m` (`ntfscp.c:612-640`, `:1086`).
- NTFS-VAL-DATA-006: truncating to 0 makes the attribute resident (`attrib.c:6539`); the non-resident empty form remains only if that fails, so ntfs-3g does not produce it on purpose. Byte edit.
- NTFS-VAL-INFO-004: ntfs-3g updates the sizes in every `$FILE_NAME` index entry when the inode is closed (`libntfs-3g/inode.c:799 ntfs_inode_sync_file_name`), so it does not produce stale copies; byte edit.

## ntfs-3g: named streams [NTFS-VAL-DATA-007, NTFS-VAL-RECORD-008, an unknown case; NTFS-VAL-RECORD-008]

- `setfattr -n user.<name>` adds a `$DATA:<name>` to a file or folder; windows stream interface does the same by `name:stream`. `src/ntfs-3g.c:3710-3735`, `ntfs-3g.c:2325-2352 ntfs_fuse_create_stream`
- NTFS-VAL-RECORD-008 / NTFS-VAL-RECORD-008: on a folder this leaves the record flag 0x0002 and no unnamed stream.
- an unknown case: names pass through; `windows_names` (off by default) would refuse forbidden characters. 255-character limit under the Linux xattr name limit (255 bytes including `user.`): reachable only with the windows stream interface; `unobserved`.
- ntfscp `-N name` writes a named stream and `-a` another attribute type, on an unmounted image. `ntfsprogs/ntfscp.c:126-131`, `ntfscp.c:1060-1070`

## ntfs-3g: attribute lists [NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, NTFS-VAL-ATTRLIST-003, an unknown case, NTFS-VAL-ATTRLIST-004, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006, NTFS-VAL-ATTRLIST-002; an unknown case; NTFS-INV-LIST-001..an unknown invariant]

- When a base record has no room (many streams, hard links, or a long run list), `$ATTRIBUTE_LIST` is added, one entry per attribute, length `(26 + 2×name + 7) & ~7`. `libntfs-3g/inode.c:1117 ntfs_inode_add_attrlist`, `libntfs-3g/attrlist.c:190 ntfs_attrlist_entry_add`
- Attributes from `$FILE_NAME` on are moved to extension records; `$STANDARD_INFORMATION` stays, `$INDEX_ROOT` and `$MFT:$DATA` are not moved. `inode.c:1304-1380 ntfs_inode_free_space`
- The list starts resident and becomes non-resident when it grows (size capped at 0x40000: `attrib.c:3937`). The exact threshold: `unobserved` (NTFS-VAL-ATTRLIST-001 few streams or hard links, NTFS-VAL-ATTRLIST-002 hundreds).
- NTFS-VAL-ATTRLIST-003 / NTFS-VAL-ATTRLIST-004: a run list too long for one record is split, each later piece with its `LowestVcn` in the list entry. `attrib.c:6185-6215 ntfs_attr_update_mapping_pairs_i`. Needs heavy fragmentation. Sizes are written to the attribute found by the name lookup, the first piece (`attrib.c:6238-6256`).
- an unknown case: extension records are reused where space allows (`attrib.c:5049 ntfs_attr_record_move_away`), so order by record number is not controlled.
- NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006: many hard links give repeated `$FILE_NAME` entries; many named streams give entries of differing length. NTFS-VAL-ATTRLIST-002: the list ends at its value size.
- LIST invariants: make this form, then byte-edit the list.

## ntfs-3g: hard links [NTFS-VAL-ATTRLIST-005, NTFS-VAL-INFO-004, a removed case (the metadata files in the reserved ...)]

- `ln` adds a POSIX `$FILE_NAME` and index entry and raises the link count; no limit check was found. `dir.c:2204 ntfs_link_i`

## ntfs-3g: $MFT growth and fragmentation [NTFS-VAL-MFT-001, NTFS-VAL-MFT-002, NTFS-VAL-MFT-003, NTFS-VAL-MFT-004; NTFS-DMG-MFT-008, NTFS-GRD-MFT-009]

- Creating files extends `$MFT:$DATA` in 16-record steps; its clusters are allocated ahead of the initialized size, so allocated > initialized (NTFS-VAL-MFT-004; stale content `unobserved`). `mft.c:1036 ntfs_mft_data_extend_allocation`, `mft.c:1260 ntfs_mft_record_init`
- NTFS-VAL-MFT-001: a second run appears when the space after `$MFT` is taken; layout not forcible by an option.
- NTFS-VAL-MFT-002: when record 0 is full `$MFT` gets an attribute list (`mft.c:690-710 ntfs_mft_attr_extend`); record 15 is used first for the `$MFT` extent (`mft.c:1455-1495`), other records may follow from the lowest free one. It needs very heavy fragmentation.
- NTFS-VAL-MFT-003: with `-c 512` records span two clusters; whether one straddles two runs depends on run lengths (ntfs-3g extends in 16-record steps): `unobserved`; byte edit.
- NTFS-DMG-MFT-008 / NTFS-GRD-MFT-009: byte edits of record 0 or an extension record (mirror at the offsets in the bases).

## ntfs-3g: $MFTMirr [an unknown case; NTFS-DMG-MFT-008]

- Mirrored records = 4, or cluster size / record size when the cluster is larger than 4 records. `libntfs-3g/bootsect.c:315-319`
- Record writes below that number are copied to the mirror (`mft.c:168-175`), so ntfs-3g keeps all mirrored records current. A stale mirror needs a byte edit (cluster > 4096 base, e.g. `-c 8192`).

## base: file records in general [NTFS-VAL-RECORD-001, NTFS-VAL-RECORD-002, an unknown case, an unknown case, an unknown case, NTFS-VAL-RECORD-004, NTFS-VAL-RECORD-005, NTFS-VAL-RECORD-006, NTFS-VAL-RECORD-007, NTFS-VAL-RECORD-009; a removed case (the metadata files in the reserved ...), an unknown case; NTFS-VAL-ATTR-001; NTFS-VAL-DATA-009]

- NTFS-VAL-RECORD-001: any resident value or name crossing offset 0x1FE or 0x3FE; put a resident stream of a chosen size in a 1024-byte record (ntfs-3g); position is computed from the attribute lengths, `unobserved` otherwise.
- NTFS-VAL-RECORD-002 / an unknown case: `mkntfs -s 4096` gives 4096-byte records and sectors; first attribute 0x48. On a file image this needs a sector count from size / 4096.
- an unknown case: 0x38 (1024) and 0x48 (4096).
- an unknown case: remnants after the end marker come from removing attributes; content `unobserved`. NTFS-VAL-RECORD-004: delete a file through the mount; what stays in the freed record: `unobserved`.
- NTFS-VAL-RECORD-005: mkntfs records 16-23 are **not** all zero (formatted `FILE` records); the all-zero form needs Windows XP or a byte edit.
- NTFS-VAL-RECORD-006: extension records, see attribute lists. NTFS-VAL-RECORD-007: reuse a freed record to raise the sequence number (ntfs-3g); base mkntfs records 1-15 already carry sequence = number.
- NTFS-VAL-RECORD-009: records 9 and 24-26 (flags 9 and 0x0D).
- a removed case (the metadata files in the reserved ...), an unknown case: in both bases (records 12-15 unnamed).
- NTFS-VAL-ATTR-001: `$Secure`, `$BadClus`, `$UpCase` in both bases.
- NTFS-VAL-DATA-009: record 8 `$Bad` in both bases.

## ntfs-3g: forms it does not write [NTFS-VAL-REPARSE-005, NTFS-DATA-010; NTFS-VAL-WOF-001..NTFS-VAL-WOF-005, an unknown case; NTFS-CHK-WOF-006, NTFS-GRD-WOF-007; NTFS-VAL-ATTR-002, NTFS-VAL-ATTR-003; NTFS-VAL-RECORD-003]

- mkntfs writes only 3.1; no 1.2 or 3.0 volume (NTFS-VAL-RECORD-003, NTFS-VAL-ATTR-003, NTFS-DATA-010). `mkntfs.c:5004`
- No XPRESS or LZX compressor was found in the traced code for WOF, and Data Deduplication is not written: use `windows-compact` / `windows-dedup` (WOF invariants are byte edits of such an image). ntfs-3g can set raw reparse data through `system.ntfs_reparse_data` (`libntfs-3g/xattrs.c:88`), so a hand-made form is possible but not traced: `unobserved`.
- NTFS-VAL-ATTR-002: `system.ntfs_efsinfo` writes `$LOGGED_UTILITY_STREAM` `$EFS` only with the `efs_raw` mount option (`xattrs.c:87`, `xattrs.c:541-560`); `$TXF_DATA` is not written.

## ntfs-3g: invariants that are byte edits of a base [NTFS-GRD-DATA-015..NTFS-GRD-DATA-018; NTFS-GRD-ATTR-006..NTFS-GRD-ATTR-008, an unknown invariant..NTFS-INV-ATTR-006; NTFS-DMG-RECORD-010..NTFS-GRD-RECORD-012, NTFS-INV-REC-005..NTFS-GRD-RECORD-013]

- No writer makes these; edit a mkntfs base (records at 0x4000 + n × 0x400, attribute offsets from the record table above) or a volume with the form made by ntfs-3g. Records carry an update sequence array, so an edit at offset 0x1FE/0x1FF or 0x3FE/0x3FF of a record must go to the array entry.
- `ntfssecaudit` and `system.ntfs_*` xattrs: no stub in this list needs them beyond those above.
