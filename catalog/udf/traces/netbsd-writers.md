# Trace: NetBSD newfs_udf and makefs -t udf (src netbsd-10-branch-867ccd5d)

Pointers are `src:<path>:<line> <symbol>` (NetBSD tree). makefs udf compiles the same `sbin/newfs_udf/udf_core.c` (usr.sbin/makefs/udf/Makefile.inc: SRCS += udf_core.c, .PATH has sbin/newfs_udf), so "core" claims hold for both tools. The pinned tree is the netbsd-10 branch tip, not netbsd-10-1-RELEASE (sources.json note). Nothing was run; every layout value is derived from the code, not measured.

## newfs_udf: what a file image can be

- On a regular file the tool always emulates MMC profile 0x01 ("disc"): no option sets `emul_mmc_profile` (src:sbin/newfs_udf/newfs_udf.c:140 main sets -1; src:sbin/newfs_udf/udf_core.c:3155 udf_update_discinfo sets 0x01 when -1 and S_ISREG).
- Profile 0x01 = class DISC, capabilities REWRITABLE + HW_DEFECTFREE, not SEQUENTIAL (udf_core.c:3155). So newfs_udf on a file yields FORMAT_REWRITABLE only; FORMAT_SPAREABLE, VAT, WORM and LOW are never set (udf_core.c:4355 udf_derive_format). Only the metadata partition (FORMAT_META) is optional. VAT and sparable need makefs -T or a real device (device behaviour `unobserved`).
- Strategy type is 4 on every FE/EFE, max_num_entries 1; never 4096 (udf_core.c:2420 udf_create_new_fe, udf_core.c:2522 udf_create_new_efe). FORMAT_WORM only changes lvis_size and is unreachable (udf_core.c:290 udf_calculate_disc_layout). So strategy 4096 is never written by either tool.

## newfs_udf:-v and -V

- Defaults: min_udf 0x201, max_udf 0x250 (newfs_udf.c:140 main; udf_core.c:105 udf_init_create_context sets 0x102/0x250 first).
- -v sets min (a_udf_version, "0xabc" or "a.bc"); if min > max then max = min. -V sets max; if min > max then min = max (newfs_udf.c:140 main).
- udf_derive_format (udf_core.c:4355): META raises min to 0x250 (:4456); with no META/LOW/VAT and max > 0x200, max is clamped to 0x201 (:4461); no VAT/SPAREABLE and max <= 0x150 gives min 0x102 (:4465); min < 0x200 or max < 0x200 gives dscrver 2 and max 0x150 (:4471); min > max is refused EPERM (:4477); a version outside {0x102,0x150,0x200,0x201,0x250,0x260} is refused (:4484).
- Forms on a file: default = min 0x201, max 0x201, dscrver 3, one type-1 map, NSR03, EFE root. `-V 1.50` = dscrver 2: NSR02 (partition contents regid, VRS), descriptor_ver 2 in every tag (udf_core.c:~620 udf_inittag), FE root (udf_core.c:2750 udf_create_new_rootdir), min 0x102 max 0x150. `-v 2.50` = META on, min = max = 0x250. `-v 2.60` = min = max = 0x260 and META on (min >= 0x250); no LOW on a file; layout equals the 2.50 form; whether that is a valid 2.60 volume is `unobserved`.
- Versions are written to the LVID implementation use (min_udf_readver, min_udf_writever, max_udf_writever; udf_core.c:1500 udf_update_lvintd lines 1536-1541), to UDF regid suffixes (udf_core.c:793 udf_add_udf_regid uses min_udf) and to the VAT 2.00 header (udf_core.c:2834 udf_append_VAT_file).

## newfs_udf:-M

- `-M` sets `req_disable |= FORMAT_META` (newfs_udf.c:140 main); udf_derive_format clears META and LOW (udf_core.c:4443). META is only ever on when min >= 0x250. So `-v 2.50 -M`: META off, max clamped to 0x201 (:4461), min 0x250 > max: refused EPERM (derived, `unobserved` at run time). `-M` alone is a no-op.

## newfs_udf:-p

- meta_perc = a_num, clamped 1..99; default UDF_META_PERC 20 (newfs_udf.c:140 main; udf_core.h:111). `meta_part_size_lba = part_size_lba*perc/100`, minimum 32, rounded down to meta_blockingnr (udf_core.c:290). Only effective with META.

## newfs_udf:-s -S -B

- -s: `emul_size`; file opened O_RDWR|O_CREAT|O_TRUNC, ftruncate to the size, `last_sector = size/secsize - 1` (udf_core.c:3155). Size 0 on a file leaves an empty file: failure path `unobserved`.
- -S: `emul_sectorsize = MAX(512,n)`; written as LVD lb_size (udf_core.c:1175 udf_create_base_logical_dscr). `context.sector_size` is initialised 512 (udf_core.c:105) and I found no assignment from emul_sectorsize in newfs_udf.c; udf_do_newfs_prefix refuses when `mmc_discinfo.sector_size > context.sector_size` (udf_core.c:4711). So -S above 512 is probably refused by newfs_udf here (hypothesis; assignment not found, `unobserved`). makefs sets `context.sector_size = fsopts->sectorsize` (usr.sbin/makefs/udf.c:1167 udf_makefs), so makefs does 2048.
- -B: `emul_packetsize` clamped 1..32 -> ti.packet_size (udf_core.c:3291 udf_update_trackinfo). udf_get_blockingnr: packet <= 1 gives 64 for profile 0x01, else the packet size (udf_core.c:4624). Blockingnr sets VDS size MAX(16,b), LVIS size, partition alignment.

## newfs_udf:-L -P -t -c -F

- -L logical volume name (default "anonymous"); -P "[volset:]primary"; defaults: primary = 8 hex digits of random(), volset = 16 hex digits (random + time in high 32 bits), fileset name always "anonymous" (no option); limits 128/32/128/32 else EINVAL (udf_core.c:4501 udf_proces_names). Names are written to LVD (udf_core.c:1175), FSD (udf_core.c:1589 udf_create_fsd), PVD (udf_core.c:1020). Timestamps are "now" (udf_core.c:1002 udf_set_timestamp_now), so images are not reproducible; a fixture must pin -L/-P and accept varying times.
- -c surface check runs only for SPAREABLE (udf_core.c:4711), -F only matters for sequential discs (udf_core.c:4355), -t sets gmtoff: no layout effect on a file image.

## base: newfs_udf -v 2.50 -s <size> (metadata partition)

Values in LBAs for 512-byte sectors, profile 0x01, blockingnr 64 (packet 1); formulas from udf_core.c:290 udf_calculate_disc_layout:
- first_lba 0 (udf_core.c:3291). VRS at ceil(32 KiB/sector) = 64: BEA01, NSR03, TEA01 consecutive (udf_core.c:4557 udf_write_iso9660_vrs). Sectors from track start up to partition start are zeroed first (udf_core.c:4711).
- Anchors: 256, last-256, last (three; udf_core.c:290, written at :4711; anchor CRC length 512-16, udf_core.c:633 udf_create_anchor). Main VDS at 256+blockingnr, size MAX(16,blockingnr); reserve VDS ends at anchors[1] (`vds2 = anchors[1]+1-vds2_size`). Each VDS: PVD, partition descriptor (one, number 0), unallocated space descriptor, LVD, implementation use VD, terminator (udf_core.c:4711).
- LVID sequence: size MAX(8192/sector, 2*blockingnr) sectors; an open LVID and terminator first, rewritten closed in postfix (udf_core.c:4711, :5034 udf_do_newfs_postfix).
- Partition start after the LVIS rounded up to align_blockingnr (spareable blockingnr when SPAREABLE or META, udf_core.c:376); end rounded down.
- Partition descriptor: flags 1, part_num 0, contents "+NSR03", access_type OVERWRITABLE (2) (udf_core.c:4355 sets, :1091 udf_create_partitiond writes), start_loc, part_len, unallocated space bitmap at partition block 0 (length = bitmap bytes), freed space bitmap absent.
- LVD: map 1 = type 1 (part 0), map 2 = metadata map; n_pm 2. FSD location {part 1 (metadata_part), layout.fsd} (udf_core.c:1175).
- Metadata map (type 2; id "*UDF Metadata Partition"; vol seq 1; part_num 0): meta_file_lbn, meta_mirror_file_lbn, meta_bitmap_file_lbn from layout, alloc_unit_size = meta_blockingnr, alignment_unit_size = meta_alignment, flags = 0 (METADATA_DUPLICATED never set although a mirror file is written) (udf_core.c:1346 region udf_add_logvol_part_meta).
- Backing partition blocks: unallocated bitmap at 0; meta file ICB at the next block; meta bitmap file ICB after it (0xFFFFFFFF if READONLY); mirror ICB at the last block (`part_size_lba-1`); metadata bitmap space; metadata partition area at ROUNDUP(pos, meta_alignment), size meta_perc rounded to meta_blockingnr = MAX(meta_alignment,32), meta_alignment = MAX(blockingnr, spareable_blockingnr) (udf_core.c:290).
- Inside the metadata partition (partition 1): FSD block 0, root directory block 1 (udf_core.c:290, branch metadata_part != data_part).
- Metadata files: EFEs (never FEs) of types META_MAIN (250), META_MIRROR (251), META_BITMAP (252), unique_id 0, short_ad allocation. Main and mirror carry the same single extent (the metadata area; "XXX no support for metadata mirroring yet"); the bitmap file maps the bitmap space; extents capped at UDF_EXT_MAXLEN rounded to meta_blockingnr (udf_core.c:2640 udf_append_meta_mapping_to_efe, udf_core.c:2678 udf_create_meta_files). They are written in postfix (udf_core.c:5034).
- Root directory: EFE (dscrver 3), type DIRECTORY, one parent FID, link_cnt 1, in-ICB, partition metadata_part (udf_core.c:2750). FSD: ichg_lvl 3, max 3, charset lists 1, rootdir ICB {len sector_size, part metadata_part} (udf_core.c:1589).
- Every FE gets a file-times extended attribute (creation time; type UDF_FILETIMES_ATTR_NO, subtype 1) so l_ea != 0 (udf_core.c:2420 udf_create_new_fe; EFE analogue at :2522 not read in full, `unobserved`).
- Image length = -s value exactly (ftruncate, udf_core.c:3155). Data partition bitmap covers the whole partition and marks the metadata area, files and bitmaps allocated (udf_core.c:1704 udf_mark_allocated).
- Checksums: tag checksum and CRC set by udf_validate_tag_and_crc_sums on write (udf_core.c:~600); per-type verification `unobserved`.

## base: newfs_udf -s <size> (default, no metadata partition)

- Format REWRITABLE only; data_part = metadata_part = fids_part = 0; one type-1 map; FSD and root directory follow the unallocated bitmap in the partition (udf_core.c:290, branch metadata_part == data_part); max clamped 0x201, dscrver 3, EFE root, strategy 4, in-ICB; three anchors; VDS pair; closed LVID; VRS NSR03.

## base: newfs_udf -V 1.50 -s <size> (UDF 1.50 form)

- dscrver 2: NSR02, descriptor_ver 2 in all tags, FE root directory, no EFE, no META. Regid revisions use min_udf 0x102. No sparable (defect-free profile).

## makefs -t udf: options and defaults

- Options: T disctype, L loglabel, P discid, t tz, v minver, V maxver, p metaperc, c checksurface, F forceformat (usr.sbin/makefs/udf.c:115 udf_prep_opts). Defaults min_udf 0x102, max_udf 0x250 ("0x260 is not ready"), sector 512, profile -1 (becomes 0x01 on a file) (udf.c:115 udf_prep_opts). -v/-V above 0x250 are refused "maximum supported version is UDF 2.50" (udf.c:194 udf_parse_opts); makefs cannot write 2.60.
- With min 0x102 default and no META/VAT/SPAREABLE: max clamps to 0x201, then min 0x102 < 0x200 gives dscrver 2 and max 0x150: NSR02, FE, LVID min versions 0x102; dscrver 3 (NSR03/EFE) needs minver=2.00 or higher (sbin/newfs_udf/udf_core.c:4461-4474; derived).
- No -M equivalent; metadata partition needs minver=2.50.

## makefs -t udf:-T (disc type)

Maps to emul_mmc_profile (udf.c:194 udf_parse_opts): cdrom 0x00, dvdrom 0x10, bdrom 0x40, dvdram 0x12, bdre 0x43, disk 0x01, cdr 0x09, dvdr 0x1b, bdr 0x41, cdrw 0x0a, dvdrw 0x1a; other = error. Every non-disk choice sets sector size 2048; standard sizes fix the image size (stdsize), rom kinds set only a maximum. Resulting formats (udf_core.c:3155 capabilities, :4355 derive):
- disk 0x01 and bdre 0x43: REWRITABLE (+META if min >= 2.50); type-1 map [+ metadata].
- cdrom/dvdrom/bdrom (0x00/0x10/0x40): same capabilities as disk, plus FORMAT_READONLY (udf_readonly_format, udf.c:83): no unallocated bitmap, no metadata bitmap file (meta_bitmap = 0xFFFFFFFF), access type READ_ONLY (udf_core.c:4355).
- dvdram 0x12: not in the udf_update_discinfo switch, so "unknown or unimplemented device type" (refused; derived from udf_core.c:3155 default case).
- cdr 0x09, dvdr 0x1b, bdr 0x41: SEQUENTIAL, FORMAT_WRITEONCE|SEQUENTIAL|VAT, access type WRITE_ONCE, min raised to 0x150.
- cdrw 0x0a, dvdrw 0x1a: REWRITABLE, not defect free, FORMAT_SPAREABLE (min 0x150), META if min >= 2.50.
- FORMAT_LOW needs MMC_CAP_PSEUDOOVERWRITE (never set) and FORMAT_WORM a non-sequential write-once class (none): both unreachable.

## makefs -t udf: VAT forms (-T cdr, dvdr, bdr)

- Versions: default min 0x102 raised to 0x150, max 0x250 (VAT exempts the clamp); min 0x150 < 0x200 gives dscrver 2 and max 0x150: the default is the VAT 1.50 form. The VAT 2.00 form (dscrver 3) needs minver=2.00 or higher (sbin/newfs_udf/udf_core.c:4451-4474).
- Maps: type-1 (part 0) then virtual (type 2, id "*UDF Virtual Partition", part 0): data_part 0, metadata_part 1 (the virtual partition), fids_part = data_part (udf_core.c:290; :1432 udf_create_logical_dscr; udf_add_logvol_part_virtual). FSD, root and file ICBs live in the virtual partition.
- Layout: one anchor only (256); VDS2 follows VDS1 directly; lvis_size 2; no unallocated bitmap (partition descriptor bitmap fields zero) (udf_core.c:290, :4711). The LVID is the open one and is not rewritten closed (postfix skips it for SEQUENTIAL, udf_core.c:5034).
- VAT 2.00: data = struct udf_vat header (header_len, impl_use_len 0, logvol_id from LVD, prev_vat 0xFFFFFFFF, num_files, num_directories, min_udf_readver, min_udf_writever, max_udf_writever) then 4-byte entries starting at offsetof(struct udf_vat, data) (udf_core.c:2806 udf_prepend_VAT_file, udf_core.c:2834 udf_append_VAT_file). ICB (udf_core.c:2885 udf_create_VAT): EFE with file type VAT (248), long_ad allocation, one long_ad to the data, inf_len = obj_size = VAT size, l_ad 16 (the `#if 1` branch; the FE alternative is compiled out, `unobserved`).
- VAT 1.50: entries then tail "*UDF Virtual Alloc Tbl" regid + prev_vat 0xFFFFFFFF; ICB is an FE, file type UNKNOWN (0), long_ad allocation, with extended attribute "*UDF VAT LVExtension" (type 2048, subtype 1, 4 bytes impl use, unique_id_chk, num_files, num_directories, logvol_id) (udf_core.c:2885 udf_create_VAT; struct sizes `unobserved`).
- Writeout: VAT data in the data partition at alloc_pos[data_part], VAT ICB in the next block, then copied for the rest of the blocking packet (udf_core.c:3024 udf_writeout_VAT). On a file makefs then truncates the image just after the last allocation (usr.sbin/makefs/udf.c:1167 udf_makefs, "Truncing the disc-image to allow for VAT"), so the VAT ICB is at the end of the file and the file is shorter than the partition length.
- File allocation on VAT media is long_ad (see file entries below).
- NetBSD reader/VAT validation: `unobserved` (sys/fs/udf/udf_subr.c not read).

## makefs -t udf: sparable forms (-T cdrw, dvdrw)

- Flags REWRITABLE+SPAREABLE, min 0x150 (udf_core.c:4396, :4454); default max clamped 0x201, then min 0x150 < 0x200 gives dscrver 2 and max 0x150; dscrver 3 needs minver=2.00 or higher (sbin/newfs_udf/udf_core.c:4461-4474).
- spareable_blocks 32 for class CD else 512 (udf_core.c:4668 udf_spareable_blocks). spareable_blockingnr = drive blockingnr (32 cdrw; 16 dvdrw when packet <= 1) but forced to 32 when min_udf <= 0x200 (udf_core.c:4681 udf_spareable_blockingnr): default makefs min 0x102 gives 32 for both; 16 needs minver >= 2.01.
- Two sparing tables of spareable_blockingnr sectors at spt_1 (start of aligned area) and spt_2 (end); spare area after the first (udf_core.c:290). Content: tag SPARING_TABLE, id "*UDF Sparing Table", rt_l = spareable_blocks, seq 0, every entry org 0xFFFFFFFF map = spare area + i*blockingnr (udf_core.c:1346 udf_create_sparing_tabled); written as whole packets (udf_core.c:4711).
- Sparable map (type 2, id "*UDF Sparable Partition", part 0): packet_len = spareable_blockingnr, n_st 2, st_size = whole spare area bytes, st_loc = {spt_1, spt_2} (udf_core.c:1346 udf_add_logvol_part_spareable). The partition descriptor still has number 0.
- -c runs the surface check only here (udf_core.c:4711); on a file `unobserved`.

## makefs -t udf: file entries and allocation

- FE if dscrver 2 else EFE for every file, directory, symlink (udf.c:656 udf_create_new_file). Strategy 4, initially in-ICB (udf_core.c:2420, :2522).
- In-ICB when `udf_datablocks(chunk) == 0` (udf.c:361 udf_datablocks; udf.c:806 udf_copy_file; udf.c:406 udf_file_inject_blob); else data blocks via udf_data_alloc, converted to short_ad or long_ad (udf.c:483 udf_append_file_mapping).
- short_ad iff the piece's partition equals metadata_part (udf.c:530). Plain, sparable, read-only volumes (metadata_part = data_part): short_ad. META volumes: file data is allocated in data_part (0) while metadata_part is 1, so long_ad with partition 0. VAT volumes: data in part 0, metadata_part 1, long_ad. (Derived.) Adjacent pieces merge up to UDF_ROUNDDOWN(UDF_EXT_MAXLEN, sector) (udf.c:483).
- Directories FE/EFE type DIRECTORY, FIDs in-ICB when small else in fids_part (udf_core.c:4329 udf_fids_alloc); symlinks SYMLINK with udf_encode_symlink (udf.c:873 udf_populate_walk); hard links share the ICB, link_cnt = nlink (udf.c:806).
- Indirect entries (tag 259) and terminal entries (tag 260): I found no code in the files read that writes them; so ICB-chain cases are not producible by these tools (`unobserved`: no grep of the whole tree). 
- Unique ids: context starts 0x10, root directory 0 (udf_core.c:5012 udf_do_rootdir); makefs resets to 0 before populate (udf.c:1167).

## makefs -t udf: size and length

- Estimate = data + metadata + meta_perc share + bitmaps + 256 + 256 + 1024 sectors, rounded to blockingnr, minimum 512 KiB; refuses when a given size is smaller ("won't fit on disc!") (udf.c:1047 udf_enumerate_and_estimate). Image length = MAX(emul_size, size); truncated only on VAT.

## Not traced

- NetBSD kernel driver writes (sys/fs/udf: VAT update at unmount, metadata bitmap upkeep, sparing at mount, indirect entries on rewrite): `unobserved`.
- Struct sizes (part_map_1/2, udf_vat, oldvat tail, FE/EFE headers): headers not read; field offsets for edits come from the record-format tables.
