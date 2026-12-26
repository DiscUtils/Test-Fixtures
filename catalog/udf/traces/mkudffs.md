# mkudffs trace (udftools 2.3)

Source: `udftools:mkudffs/` at tag 2.3 (paths below are inside it; `include/` and `libudffs/` too). Writer: udftools mkudffs 2.3.
Order matters on the command line: options are parsed in one `getopt_long` loop (options.c:154), and several options check state set by an earlier one.
General flow: main.c:331 `main` -> `udf_init_disc` (mkudffs.c:49) -> `parse_args` (options.c:135) -> `split_space` (mkudffs.c:310) -> `setup_mbr/vrs/anchor/partition/vds` (main.c:432-436) -> `write_disc` (mkudffs.c:596) -> `write_func` (main.c:255).
mkudffs creates no user files and no `lost+found` (the code is under `#if 0`, mkudffs.c:1102). Every file it writes is listed under `## files created`.

## general: defaults and flow

- `udf_init_disc` sets blocksize 2048, flags `FLAG_LOCALE`, mode 0755 (mkudffs.c:60-62), copies the default descriptors (defaults.c:94-537) and calls `udf_set_version(disc, 0x0201)` (mkudffs.c:209). The default revision is 2.01.
- Descriptor tags: `descVersion` 3 in every default (defaults.c:99,143,...); `tagSerialNum` 1. The tag version does not change with the revision (no code sets 2).
- The PVD `volSetIdent` is `\x08` + 16 hex digits of (time_t, random) + `LinuxUDF`, `volSetIdent[127]` = its strlen (mkudffs.c:111-114). Timestamps come from `gettimeofday` and `localtime` (mkudffs.c:64-100). Output varies per run; the fixture build must fix this by `--uuid` and a fixed clock, or the dump must mask it. `unobserved`: how the build logger fixes the clock.
- Blocks: `disc.blocks` is the block-count argument, else the size of the existing file or device (main.c:63-127 `get_blocks`, regular file: `st_size / blocksize`, main.c:98). A missing file needs the block-count and is created (main.c:376-379, 454-462), mode 0660. The image file length is `blocks * blocksize` only if the last extent is written: the final anchor at `blocks-1` is written, so a new file reaches that length (non-VAT); for VAT media the file ends at the last written block (see `## --vat`).
- Warning only (no refusal): fewer than 258 blocks (main.c:443).
- Block size default: image file and no `--blocksize`: media `hd` gives 512 (main.c:386-390), all other media keep 2048 (mkudffs.c:60). A block device uses `BLKSSZGET` (main.c:129-153).

## base: mkudffs defaults, image file, hd, 512-byte blocks (no options)

Command shape: `mkudffs --new-file img <blocks>` (or `mkudffs img <blocks>` with the file absent). Media is autodetected: not a block device -> `MEDIA_TYPE_HD` (options.c:880-882), blocksize 512 (main.c:386), revision 2.01, `accessType` 4 overwritable (options.c:889), type 1 partition map (options.c:1039), `FLAG_UNALLOC_BITMAP` (options.c:1055-1056), EFE on (rev >= 2.00, mkudffs.c:234-236), boot area erase (main.c:410) unless a removable whole block device (`mbr`).
Layout at blocksize B, blocks N (> 257), start_block 0 (all `split_space`, mkudffs.c:310-570):
- blocks 0 .. 32768/B-1: `RESERVED`, written as zeros unless `--bootarea=preserve` (main.c:309-327; mkudffs.c:345-346). With `mbr` block 0 is an MBR (mkudffs.c:343-344).
- VRS at block 32768/B (sector 16 in 2048 units): for B >= 2048 four blocks (BEA01, NSR03 for rev >= 2.00 else NSR02, TEA01, one empty) (mkudffs.c:349-352, 697-730); for B < 2048 the three VSDs sit at 2048-byte offsets (`2048/B`, `4096/B`), mkudffs.c:710-725.
- First anchor (AVDP, tag 2) at block 256 when N > 257 (mkudffs.c:355-356). Second anchor at N-257 only when N >= 3072 and not VAT (mkudffs.c:373-376). Final anchor at N-1 for non-VAT (mkudffs.c:379-380). All anchors point at the same MVDS and RVDS (mkudffs.c:790-793); the AVDP is built per extent in `setup_anchor`.
- MVDS: 16 blocks (`default_sizing` HD row: VDS minSize 16, defaults.c:51), starting at `(start_block + 96)/align*align` = block 96 for N >= 770, else at 0 after the reserved area (`find_next_extent_size`, mkudffs.c:401-405). RVDS: N >= 3072 at `(N-257+97)/32*32`; below that the last free extent (mkudffs.c:423-435). With N <= 257 the VDS is cut to 6 blocks and there is no RVDS (mkudffs.c:398-399, 1145).
- VDS order in each sequence, by `setup_vds` (mkudffs.c:1151-1167): PVD (block offset 0), LVD (1), PD (2), USD (3), IUVD (4), TD (5); `volDescSeqNum` of the defaults 1, 2, 3, 4, 5 (defaults.c:103,148,232,259,209). The LVID goes to its own extent: 1 block, or 8192 bytes for overwritable and rewritable media when N > 257 (mkudffs.c:395-396); a TD follows the LVID in the extent when it is more than 1 block (mkudffs.c:1320-1324).
- Partition space `PSPACE`: the largest remaining free extent, size rounded down to a multiple of 8 for a bitmap (mkudffs.c:509-512) and to the alignment (515-516). `partitionStartingLocation` and `partitionLength` are set in `setup_pd` (mkudffs.c:1219-1220). LVID free-space and size tables are filled from it (mkudffs.c:539-554).
- In the partition (`setup_partition`, mkudffs.c:800-826): space bitmap at partition block 0 (`setup_space`; length `(24 + (blocks+7)/8)` rounded up to B; mkudffs.c:832), FSD, (stream directory), root directory, optional "Non-Allocatable Space" file. Exact block numbers come from `udf_alloc_blocks` (file.c:1110) scanning the bitmap, so FSD is the first block after the bitmap. `unobserved`: byte-exact numbers; read them from the build dump.
- File length: N*B (final anchor at N-1 is written).
- Checksums: `descCRC` is set by `query_tag` / `udf_query_tag` (file.c:88,135) over the descriptor body; the default `descCRC` constants are overwritten.

## files created

All paths use `udf_create` (file.c:707) and `udf_mkdir` (file.c:856).
- Root directory (`setup_root`, mkudffs.c:1021-1133): `ICBTAG_FILE_TYPE_DIRECTORY`; its FID to its own parent has `FID_FILE_CHAR_DIRECTORY | FID_FILE_CHAR_PARENT`, name length 0 (file.c:862). `rootDirectoryICB` in the FSD: `extLength` = B (2B for strategy 4096), partition reference 0 (1 on VAT) (mkudffs.c:1030-1038). It is FE (tag 261) for rev < 2.00, EFE (tag 266) for rev >= 2.00 and no `--noefe` (file.c:716-784).
- Stream directory (only rev >= 2.00 and not VAT, mkudffs.c:1002-1014): a file of type `ICBTAG_FILE_TYPE_STREAMDIR` created in the block after the FSD, uniqueID 0 (file.c:728-730); the FSD `streamDirectoryICB` points at it with `extLength` B. With `--noefe` and rev >= 2.00 it is still created, but as an FE (the condition tests only `udf_rev`, mkudffs.c:1002). `unobserved`: whether a reader accepts that.
- "Non-Allocatable Space" file, only when a sparing table and sparing space exist (mkudffs.c:1065): for EFE `*UDF Non-Allocatable Space` (FID characteristics `FID_FILE_CHAR_METADATA` 0x10, ICB flags `STREAM|SYSTEM`, child of the stream directory) with short_ad flags forced (mkudffs.c:1084-1088); for FE `Non-Allocatable Space` (FID `FID_FILE_CHAR_HIDDEN` 0x01, flags `SYSTEM`, child of the root; mkudffs.c:1094-1098). Neither gets extents; both have length 0.
- VAT file, on VAT media only (see `## --vat`).
- LVID counters: `numDirs` +1 per directory (root counts 1), `numFiles` +1 per file that is not a directory, stream directory, VAT or stream file (file.c:774-777, 836-839). So a default image: numDirs 1, numFiles 0 (the stream directory and the NAS stream file are not counted); with an FE-form NAS file (rev < 2.00 sparable) numFiles is 1.
- uniqueID: the root gets the LVID `logicalVolContentsUse` counter value; the counter then goes up by 16 when its low 32 bits are 0 (first file), else by 1 (file.c:732-738, 795-801). So the root uniqueID is 0 and the next counter value 16. Stream files get 0.
- ICB timestamps: access, modification, attr (and creation for EFE) all copy the PVD `recordingDateAndTime` (file.c:724-727, 787-789).
- `lengthAllocDescs`, `informationLength` of a directory grow with its FIDs (file.c:468-469, 500). FID `icb.extLength` is B, partition reference 0 (1 on VAT), and the FID implementation use carries the low 32 bits of the target uniqueID (file.c:451-459).

## mkudffs:--udfrev

- Parse: `--udfrev=X.Y` is read as two hex bytes (`1.50` -> 0x0150, `2.60` -> 0x0260), or a plain hex number with no dot (`0x...` form via `strtou16(..., 16)`) (options.c:173-195). Accepted by `udf_set_version` (mkudffs.c:212-231): 0x0101, 0x0102, 0x0150, 0x0200, 0x0201, 0x0250, 0x0260. Anything else: "Invalid value for option --udfrev", exit 1 (options.c:189-193). Revision 0 is also refused.
- `--media-type` after `--udfrev` is refused (options.c:603-607).
- What the revision changes (`udf_set_version`, mkudffs.c:234-306): >= 0x0200 -> `FLAG_EFE` on and PD `partitionContents` `+NSR03`; below -> EFE off and `+NSR02` (mkudffs.c:234-243). The VRS carries NSR03 or NSR02 by the same condition (mkudffs.c:717-720). `UDFRevision` in the domain identifier suffix of LVD and FSD, the IUVD and sparing identifier suffixes, and the defaults for VAT, sparable and virtual map identifiers (mkudffs.c:245-269).
- LVID impl use: `minUDFReadRev`, `minUDFWriteRev`, `maxUDFWriteRev` = the revision; but for 2.60 `minUDFReadRev` = 0x0250 (mkudffs.c:293-298); for 1.01 all three are 0 (mkudffs.c:279-290). `default_vat20` min and max revisions get the revision for >= 2.00 (mkudffs.c:271-276).
- The domain identifier `ident` is `*OSTA UDF Compliant` (`UDF_ID_COMPLIANT`, defaults.c:158) with `domainFlags` 0, except `--read-only` (below).
- Refusals by combination (options.c:953-962, 1042-1047): revision below 1.50 with media dvdrw/dvdr/cdrw/cdr: error; revision below 2.50 with `bdr`: error; **revision >= 2.50 without VAT: error "UDF revision above 2.01 is not currently supported for specified media type"** (no metadata partition writer, "TODO" at options.c:1042). So 2.50 and 2.60 are writable only on `--vat` / cdr, dvdr, bdr media. 2.50 and 2.60 with a metadata partition cannot be made by mkudffs 2.3.
- `--media-type=bdr` sets revision 0x0250 when none was given (options.c:658, 944-945) and refuses a lower one after the fact; `--udfrev` is then free to say 2.60 (parse order: media first).
- Per-revision effects on file writing: FE versus EFE (see `## files created`); stream directory for >= 2.00 non-VAT; VAT 1.50 form (type 0x?? VAT15 file with `*UDF Virtual Alloc Tbl` trailer) below 2.00 versus VAT 2.00 form from 2.00 (mkudffs.c:1439-1490); EA checksum text rules for rev < 2.00 (file.c:681-687); sparable packet length 32 for rev <= 2.00 (options.c:1029-1032).
- Strict mount flag and "descVersion 2 vs 3": mkudffs always writes descVersion 3 (defaults). `unobserved`: any option for 2.

## mkudffs:--media-type

- Values `hd, dvd, dvdram, dvdrw, dvdr, worm, mo, cdrw, cdr, cd, bdr` (options.c:608-660). Twice: error (598-602). After `--udfrev`: error (603-607). Not given: autodetect (728-884): image file or non-optical device -> `hd`; optical drives by MMC profile (a build host has none). `unobserved`: any media-type autodetect on an optical device.
- Per media (options.c:886-951): access type of the PD, plus flags:
  - hd: `accessType` 4 (overwritable). dvdram: 4. dvd and cd: 1 (read only). dvdrw: 4 and sparable on. cdrw: 3 (rewritable) and sparable on. dvdr: 2 (write once) and VAT. cdr: 2, VAT, and `--minblocks` default `300*2048/blocksize` (options.c:934). bdr: 2, VAT, revision 2.50 default. worm: 2, `FLAG_BLANK_TERMINAL`, strategy 4096 by default. mo: 3, `FLAG_BLANK_TERMINAL`, strategy 4096.
- Sizing row `default_media[media]` (defaults.c:33-45, mkudffs.h:34-44): hd/cd/cdr/dvd/dvdram row 0 (align 1, VDS min 16, LVID min 1); worm/mo row 1 (VDS min 255; LVID 1/50 of the disc, min 10); cdrw row 2 (align 32; VDS 32; LVID 32; sparing table 5; sparing space 1024); bdr row 3 (align 32; VDS 16; LVID 1); dvdrw row 4 (align 16; VDS 16; LVID 16; table 5; space 1024); dvdr row 5 (align 16; VDS 16; LVID 1) (defaults.c:47-92). Note the media enum order differs from the row numbers.
- Boot area default: `preserve` for any media other than hd or when `--startblock` is set (main.c:405-406), so there is no zeroing of blocks 0-15 for those.
- `--media-type` does not set the block size: it stays 2048 for all but `hd` on an image file (512). For worm and mo the 4096 strategy sets ICB strategy type 4096 in each file entry and doubles directory ICB length (see `## mkudffs:--strategy`, no option text needed).
- `--read-only` interplay below.

## mkudffs:--blocksize

- `--blocksize=N`: a power of two from 512 to 32768, else error (options.c:162-172). Sets `logicalBlockSize` in the LVD (options.c:170). All layouts scale: reserved area 32768/B blocks, anchors, VRS (see base).
- Not given on an image: 512 for hd, 2048 otherwise (main.c:386-390). On a block device the sector size is used (main.c:129-153), with a warning if it is not a power of two between 512 and 32768.
- Interaction with revision and other options: none refused. Blocks of 512 with a sparable table: sparing-table length computed in blocks (mkudffs.c:384). Unallocated-table form: the number of short_ads that fit in one block limits the size (mkudffs.c:914-918, "Creation of so large filesystems with unalloc table not supported").
- `--bootarea=mbr:N` sets a separate `blkssz` for the MBR (options.c:521-530, not a UDF field).

## mkudffs:--spartable

- `--spartable[=N]`, N from 1 to 4, default 2 (options.c:148,551-569). Refused if `--vat` was given before it ("Cannot use Sparing Table when VAT is enabled", 562-566). `--media-type dvdrw` and `cdrw` turn sparable on without the option (options.c:620-623, 640-643, 900-902, 924-927) with 2 tables.
- Requires revision >= 1.50 (options.c:1022-1026).
- Builds a type 2 partition map `*UDF Sparable Partition` (`add_type2_sparable_partition`, mkudffs.c:1539-1583): map type 2, length `sizeof(sparablePartitionMap)` (64), `volSeqNum` 1, `partitionNum` 0, `packetLength` as chosen, `numSparingTables` N, `sizeSparingTable` set later. Identifier suffix `01 02 UNIX LINUX` then replaced by the revision in `udf_set_version` (defaults.c:328-346; mkudffs.c:266).
- Packet length: `--packetlen`, else 32 for revision <= 2.00 (DCN-5163), else the media's sparing-table alignment (options.c:1027-1035; hd gives 1, dvdrw 16, cdrw 32).
- Placement (`split_space`, mkudffs.c:453-479): table 0 at the first free extent after the MVDS (aligned), table 1 at the last free extent before the end, table 2 before the last anchor's neighbor, table 3 after the previous anchor. Sparing space (`SSPACE`) after the MVDS. The default size is 1024 blocks (`sparspace`), enforced at options.c:1079-1080. Any shortage prints "Not enough blocks on device" and exits (mkudffs.c:465-469).
- Table contents (`setup_stable`, mkudffs.c:1327-1393): `reallocationTableLen` = sparing space blocks / packetLength (at most 0xFFFF; mkudffs.c:1342-1344); every entry `origLocation` 0xFFFFFFFF (unused), `mappedLocation` = `sspace->start + i*packetlen`. `sequenceNum` 0, `sparingIdent` `*UDF Sparing Table`, tag id 0 (defaults.c:303-326; descriptor tag id written as 0, set by `set_desc(stable[0], 0, ...)`). If the table does not fit its extent the entry count is cut (mkudffs.c:1347-1364). Sparing table copies are identical.
- With an EFE root, the "Non-Allocatable Space" stream file is created (see `## files created`).
- LVID size table entries for map index 1 are set to 0xFFFFFFFF (mkudffs.c:541-545); this is the VAT layout (map 0 is the type 1 partition) but runs for any 2-map LVD. `unobserved`: effect on a sparable volume (it has one map, so the loop does not reach i = 1).

## mkudffs:--sparspace

- `--sparspace=N`: entries in the sparing space (options.c:570-584); refused unless `--spartable` came first ("Option --spartable must be specified before option --sparspace", 572-576). Note `--media-type=cdrw/dvdrw` turn on `use_sparable` internally, so `--sparspace` is accepted after them.
- Effect: `sizing[SSPACE_SIZE].minSize = N` and sparing table min 0, recomputed in `split_space` as `(sizeof(sparingTable) + N / packetLength * sizeof(sparingEntry) + B-1)/B` blocks (options.c:1072-1078; mkudffs.c:383-384). Default 1024 from options.c:1080 for hd; rows 2 and 4 already say 1024. Value 0 is replaced by 1024 only through the zero test at options.c:1079.
- Interplay: sparing space size is in blocks, the table holds N / packetLength entries, not N (`reallocationTableLen` = blocks / packetlen). `sparspace` smaller than `packetLength` gives 0 entries; `setup_stable` stops with "Not enough blocks" only when the table extent cannot hold any (mkudffs.c:1358-1361).

## mkudffs:--packetlen

- `--packetlen=N` 1 to 65535 (`strtou16`), 0 refused (options.c:585-594).
- Effect: every `sizing[i].align` = N (options.c:1068-1069), so each structure (VDS, LVID, sparing tables, sparing space, partition) starts and is rounded on an N-block boundary (mkudffs.c:391, 402-404, 496-516). And, for a sparable partition, `packetLength` in the map (options.c:1027-1028, mkudffs.c:1562-1563). It changes the layout even on non-sparable media (partition start and size rounded to N).
- Checked: no upper bound beyond 16 bits; no relation to the block size.

## mkudffs:--vat

- `--vat` sets `use_vat` (options.c:287-291); `--media-type cdr|dvdr|bdr` do too. Refused: revision below 1.50 (1009-1013); `--space` together with VAT (1049-1053); strategy 4096 with VAT (1058-1062, from `worm`/`mo`/`--strategy`); `--spartable` after `--vat` (562-566). Note `--vat` after `--spartable` or `--media-type cdrw` is not refused: VAT wins silently because `use_vat` is tested first (options.c:1004 vs 1020).
- LVD: two maps: type 1 partition 0 (`add_type1_partition`, options.c:1017) then a virtual map `*UDF Virtual Partition`, type 2, length 64, `partitionNum` 0 (`add_type2_virtual_partition`, mkudffs.c:1612-1652; defaults.c:376-393). `numPartitionMaps` 2, `mapTableLength` 6 + 64 = 70. The FSD and root use partition reference 1 (mkudffs.c:992-994, 1035-1036); FID ICBs also (file.c:452-454).
- No space bitmap or table in the PD (`FLAG_SPACE` forbidden, no default `FLAG_UNALLOC_BITMAP`; options.c:1055). The LVID `integrityType` is 0 (open) for VAT (mkudffs.c:1313-1314; `default_lvid` has 1 close, defaults.c:282); closing keeps it open (the VAT is the allocation).
- Allocation in the partition: `udf_alloc_blocks` appends the next block and writes it into `disc->vat` (file.c:1138-1158) with at most one block of entries ("Too many blocks for Virtual Allocation Table", 1152-1156).
- VAT file (`setup_vat`, mkudffs.c:1395-1493): placed at the last block before the alignment boundary after the last used block (mkudffs.c:1410-1413), `--minblocks` raises it (1415-1421). Revision >= 2.00: file type `VAT20` (248), FID not created, name constant `*UDF Virtual Alloc Tbl` only as an ident string; the file has an in-ICB body = `virtualAllocationTable20` header (`lengthHeader` 152, `lengthImpUse` 0, `logicalVolIdent`, `previousVATICBLoc` 0xFFFFFFFF, `numFiles`, `numDirs` from the LVID, revisions) followed by the entries (mkudffs.c:1441-1454; defaults.c:365-374). Revision < 2.00: file type `VAT15` (0), EA `*UDF VAT LVExtension` with `verificationID` = the file uniqueID, `numFiles`, `numDirs`, volume identifier, then entries, then the 36-byte trailer `virtualAllocationTable15` with `*UDF Virtual Alloc Tbl` (mkudffs.c:1458-1489; defaults.c:348-363). The VAT file itself is removed from the table (`vat_entries--`, 1442, 1459). `disc->vat_block` is printed as `vatblock=` (main.c:438-439).
- The VAT data is forced to be in-ICB: `insert_data` refuses otherwise ("Cannot insert data when inicb is not used", file.c:375, 391). So the VAT is limited by one block; a large VAT is not supported. `--ad short|long` with `--vat`: the VAT would fail through `insert_data` since the default flag changes. `unobserved`: confirm by build.
- No second anchor at N-257 and no final anchor at N-1 for unclosed VAT (mkudffs.c:372-380); the image ends at the VAT block. The MVDS at 96-ish aligned, RVDS near block 256 (mkudffs.c:413-422); first anchor 256.
- Min blocks: `--minblocks` needs VAT (options.c:998-1002).

## mkudffs:--closed

- `--closed` (options.c:282-286) sets `FLAG_CLOSED` only with VAT (else error "cannot be used without --vat or --media-type cdr/dvdr/bdr", options.c:992-996).
- Effect: second anchor goes at an aligned block after block 256 (`start = (start_block+257+1+value-1)/value*value - 1 + 256%value`, mkudffs.c:359-371), and the VAT is placed at that anchor + 256 (End-Of-Volume) (mkudffs.c:1423-1437), refused if the second anchor is unaligned or the disc is too big ("Too many blocks on device", "Second Anchor Volume Descriptor Pointer is not aligned").
- LVID `integrityType` stays 0 (open) in this code path; a closed disc in mkudffs terms means a second AVDP. `unobserved`: whether `integrityType` closes (mkudffs.c:1313-1314 sets open for all VAT).
- Not closed (default): only the first anchor at 256.

## mkudffs:--space

- `--space=freedbitmap|freedtable|unallocbitmap|unalloctable` (strncmp prefix match, so `unallocbitmapX` is accepted; options.c:667-683). Several occurrences accumulate flags. Refused with VAT (1049-1053). If none is given (non-VAT), `FLAG_UNALLOC_BITMAP` (1055).
- `setup_space` (mkudffs.c:828-978) writes the structure at partition block 0 and records it in the partition header (`partitionContentsUse`): `freedSpaceBitmap`, `freedSpaceTable`, `unallocSpaceBitmap`, `unallocSpaceTable` as short_ad `extPosition` = 0, `extLength` = table size (B, or 2B with strategy 4096) or bitmap size (mkudffs.c:837-876). Only the first matching form in the order freed bitmap, freed table, unalloc bitmap, unalloc table sets the header field, but the creation code tests `FLAG_SPACE_BITMAP` and `FLAG_SPACE_TABLE` as groups (880, 896): bitmap wins over table, and the freed and unallocated bitmap flags build the same descriptor. So **a freed-space form is written as an ordinary space bitmap descriptor/table in the same place** and the header field is the freed one, not the unallocated one. `unobserved`: whether `udf_alloc_bitmap_blocks` uses the right header field for freed forms (file.c:1012-1044 operates on a descriptor found via `phd`, mkudffs file.c:1117-1128).
- Bitmap form: `spaceBitmapDesc` (tag 264) `numOfBits` = partition blocks, `numOfBytes` = (blocks+7)/8, all bits 1 (free) except tail bits and the bitmap's own blocks cleared (mkudffs.c:880-895). The partition size is rounded to a multiple of 8 for a bitmap (mkudffs.c:511-512).
- Table form: `unallocSpaceEntry` (tag 263) in a block, ICB strategy 4 (or 4096 with numEntries 2), file type `ICBTAG_FILE_TYPE_USE`, flags `AD_SHORT`, one short_ad of type `EXT_NOT_RECORDED_ALLOCATED` (0x40000000) per 1 GiB-less-a-block piece (`max = (0x3FFFFFFF / B) * B`), at partition block 1 (+1 for 4096) onward (mkudffs.c:896-950). A terminal entry follows for strategy 4096 unless `FLAG_BLANK_TERMINAL` (952-974). Refused when more short_ads are needed than fit in one block (914-918).
- Free space in the LVID `freeSpaceTable[0]` reduced by the space structure's blocks (mkudffs.c:841,849,...).

## mkudffs:--ad

- `--ad=inicb|short|long` (prefix match; options.c:684-707) edits `default_fe` and `default_efe` ICB flags to `AD_IN_ICB` (default, 3), `AD_SHORT` (0) or `AD_LONG` (1). `extended` is not offered. Invalid: error.
- It affects every file made with `udf_create` after parsing: root directory, stream directory, the NAS file (whose AD type is forced to short, mkudffs.c:1087, 1096) and the VAT file (forced in-ICB: `insert_data` refuses other forms).
- Directory body: with `inicb` the FIDs are appended inside the ICB after the EAs, `lengthAllocDescs` = FID bytes (file.c:189-194, 271-276). With `short`/`long`: the first FID allocates one block (`udf_alloc_blocks(desc->offset, 1)`), a short_ad or long_ad (`extPosition`/`extLocation` = that block, partition reference 0, `extLength` = FID bytes) is stored at `extendedAttrAndAllocDescs[lengthExtendedAttr]`, `lengthAllocDescs` 8 or 16, `logicalBlocksRecorded` 1 (file.c:199-241, 281-323); further FIDs are appended to that block and `extLength` grows (file.c:242-264, 324-346). Never more than one extent: a directory whose FIDs exceed a block is not handled (no new extent; `unobserved`: behavior then). The extent length is the exact FID byte length, not a multiple of B (type bits 0, recorded).
- Strategy 4096: `fid->icb.extLength` = 2B (file.c:447-450).
- No type 2 (extended_ad) or other AD form is writable (ADs 4-7 refused by parse).
- Short_ad type bits for a directory: 0 (recorded and allocated). Holes, extent types 1-3 and AEDs are never written by mkudffs (only the unallocated space entry uses type 1, 0x40000000).

## mkudffs:--noefe

- `--noefe` (options.c:202-206, 964-965): clears `FLAG_EFE` after all parsing, so file entries are FE (tag 261) at any revision. Without it EFE iff revision >= 2.00 (mkudffs.c:234-241). It cannot create an EFE below 2.00: **no option writes an EFE on a 1.x volume**.
- FE form: `fileEntry` 176 bytes fixed (`default_fe`, defaults.c:434-465); EFE 216 bytes (defaults.c:467-499); EFE also fills `createTime` and `objectSize` (= informationLength; for a directory each FID length is added to both, file.c:469-470).
- The default ICB tag: strategy type 4, strategy parameter 0, `numEntries` 1, permissions `U_DELETE|U_CHATTR|U_READ|U_WRITE|U_EXEC|G_READ|G_EXEC|O_READ|O_EXEC` (defaults.c:451), `checkpoint` 1.
- The stream directory is still created as FE with rev >= 2.00 (mkudffs.c:1002-1006; see `## files created`).

## mkudffs:--uid, --gid, --mode

- `--uid=N` / `--gid=N`: 32-bit; `-1` gives 0xFFFFFFFF (unspecified) (options.c:467-500). Defaults 0. Only the root directory gets them (file.c:761-762, 823-824); every other file keeps 0 from the default (also uid 0, not 0xFFFFFFFF).
- `--mode=OCT`: octal, parsed by `strtou16(...,8)`, refused if any bit outside `0777` (so no setuid/sticky) (options.c:501-511). Default 0755.
- Root permissions word (file.c:763-771, 825-833): `(mode&0700)<<4 | (mode&070)<<2 | (mode&07)` plus `U_CHATTR` 0x2000 if owner write, `G_CHATTR` 0x100 if group write, `O_CHATTR` 0x08 if other write; **no delete bits** ("Do not allow deleting root directory"). Bit values: ecma_167.h:598-610 (O_READ 0x4, O_CHATTR 0x8, G_READ 0x80, G_CHATTR 0x100, U_READ 0x1000, U_CHATTR 0x2000). Default 0755 gives 0x3CA5; mode 0 gives 0; mode 0777 gives 0x3FFF minus delete bits. Reserved bits 15-31 are always 0; delete bits never set on the root.
- Other files (stream directory, NAS file, VAT file) keep the default permissions word of defaults.c:451 and uid/gid 0 (the `else` for a root dir only). The VAT and stream files get that word because `udf_create` only overrides for `ICBTAG_FILE_TYPE_DIRECTORY` with no parent. `unobserved`: not read for the stream directory.
- ICB `uniqueID` values: see `## files created`. No option for them.

## mkudffs:--read-only

- Not in the brief list; it sets the PD access type to 1 (read-only) if it was 4 (overwritable), and `domainFlags` soft write protect (`DOMAIN_FLAGS_SOFT_WRITE_PROTECT` 0x01) in the FSD and LVD domain identifier suffixes (options.c:970-984). Hard write protect is never set.

## mkudffs:--strategy

- `--strategy=4|4096` (options.c:538-550); `worm`/`mo` default 4096 (917-922). With 4096: each file takes 2 blocks, ICB `strategyType` 4096, `strategyParameter` 1, `numEntries` 2 (file.c:711-712, 740-745, 802-807), a terminal entry follows the root ICB unless `FLAG_BLANK_TERMINAL` (mkudffs.c:1042-1063); the root ICB `extLength` 2B (1030-1031). Refused with VAT (1058-1062). Linux v7.3 does not read strategy 4096 (`unobserved` here; see the Linux traces).

## mkudffs: options with no on-disk form of their own

`--label/--lvid/--vid/--vsid/--uuid/--fullvsid/--fsid/--owner/--organization/--contact` set strings in the PVD, LVD, IUVD, FSD (options.c:292-466). `--startblock` shifts all structures by N blocks and shifts back when a new file is created (options.c:261-270; main.c:464-469), refused with `--bootarea=mbr`. `--bootarea=preserve|erase|mbr[:N]` (options.c:512-537). `--u8/--u16/--utf8/--locale` must be the first argument. `--no-write`, `--new-file`. Not traced further.

## unobserved summary

- Exact block numbers of FSD, stream directory and root (depend on `udf_alloc_bitmap_blocks`, file.c:1012).
- Clock fixing and random volume-set identifier for a repeatable build.
- Behaviour with `--ad short|long` on VAT media; with `--space freed*`; with a directory over one block.
- Whether Linux accepts the `--noefe` rev >= 2.00 stream directory form.
- mkudffs 2.3 writes no metadata partition (revision >= 2.50 without VAT is refused, options.c:1042-1047). Metadata partition volumes, EAs, named streams, sparse files, extents of other types, user files and permissions other than the root come only from other writers or from field edits.
