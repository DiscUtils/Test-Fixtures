# mtools 4.0.50 trace (mformat, short and long names, mlabel, mattrib, FAT allocation)

Source root `mtools/4.0.50`; pointers are `<file>:<line> <symbol>`. `unobserved` marks what the code read does not settle.
Boot structs: `msdos.h:165-185 bootsector_s`, `msdos.h:136-146 fat32_t`, `msdos.h:124-131 label_blk_t`, `msdos.h:110-118 InfoSector_t`.

## mformat:entry and flow
- `mformat.c:860 mformat()`: parse options (`mformat.c:948-1128`), find the device for the drive (`mformat.c:1161-1253`), make the image if `-C` (`mformat.c:1268-1278`), build the boot sector, `calc_fs_parameters` (`mformat.c:1314`), `zero_fat` (`mformat.c:1438`), `format_root` (`mformat.c:1450`), write sector 0 (`mformat.c:1451`), write the FAT32 backup boot sector (`mformat.c:1456-1462`), free `Fs`, which flushes the FAT copies and the FSInfo sector (`init.c:68-74 fs_flush` -> `fat.c:420 fat_write`).
- Option string `i:148f:t:n:v:qu b:kK:R:B:r:L:I:FCc:Xh:s:T:l:N:H:M:S:2:30:Aad:m:` (`mformat.c:948-950`). Env `MTOOLS_DIR_LEN`, `MTOOLS_NFATS` preset dir_len and num_fat (`mformat.c:932-941`).
- Defaults (`mformat.c:794-804 initFsForFormat`): cluster_size 0 (auto), dir_len 0 (auto), fat_len 0 (auto), num_fat 2, backupBoot 0; fat_start 0 (auto).
- Guards: `-q`, `-u` refused, exit 1 (`mformat.c:1000-1005`); more than one non-option argument -> usage (`mformat.c:1130`); no drive letter and default drive not `:` -> "Drive letter missing" (`mformat.c:1137-1143`); `-t` with `-T` refused (`mformat.c:1146-1149`); no size known -> "Disk size not known" (`mformat.c:1262-1265`); image cannot hold the sectors -> device skipped (`mformat.c:1225-1230`).
- Total sectors: `-T` -> `parseSize(optarg)` (`mformat.c:984-986`; its definition is not in the files read, unit `unobserved`); otherwise tracks*heads*sectors minus `hidden % (heads*sectors)` when larger (`device.c:42-72 chs_to_totsectors`). A device from `-i img` starts with fat_bits, tracks, heads, sectors all 0 (`config.c:639-642 set_cmd_line_image`); how geometry is filled for a plain image given only `-T` is `unobserved`.
- `-C`: image made by writing one zero sector at `tot_sectors-1` (`mformat.c:1268-1278`); file length = tot_sectors * sector_size.

## base: mformat -C -f 1440
Path: `-f 1440` -> `old_dos_size_to_geom` (`mformat.c:970-979, 823-836`) -> `old_dos.c:getOldDosBySize` -> tracks 80, heads 2, sectors 18. `calc_fs_parameters` (`mformat.c:583-601`): `may_change_fat_bits` true and fat_start 0 -> `getOldDosByParams` returns row `{80,18,2, dir_len 14, cluster 1, fat_len 9, media 0xf0}` (`old_dos.c:7-14`; field order `old_dos.h` tracks, sectors, heads, dir_len, cluster_size, fat_len, media). It sets fat_start 1, cluster 1, dir_len 14, fat_len 9, fat_bits 12 and returns before any size search.
- File length 2880 * 512 = 1 474 560 bytes (sector size 512: `mformat.c:806-821`, ssize default 2 at `mformat.c:920`).
- Layout (sector: count): boot sector 0: 1; FAT copy 0 sectors 1-9; FAT copy 1 sectors 10-18 (`mformat.c:1372` dir_start = 2*9+1 = 19); root directory sectors 19-32 (14 sectors, 224 entries, `mformat.c:215-216`); data from sector 33 (`mformat.c:1373`); 2847 clusters of 1 sector. No FSInfo, no backup boot sector.
- Boot sector 0 (zeroed first, `mformat.c:1299`): jump `eb 3c 90` (`mformat.c:157-172 inst_boot_prg`: bootOffset = 36 + sizeof(label_blk_t) = 62, 62-2 = 60 < 0x80; `init_geometry_boot` first sets `eb 00 90`, `mformat.c:137-139`, overwritten); OEM name `MTOO4050` (`patchlevel.c:27 mformat_banner`, `mformat.c:140`); bytes per sector 512 (off 11, `mformat.c:1406`); sectors per cluster 1 (off 13); reserved 1 (off 14, `mformat.c:1408`); FAT count 2 (off 16, `mformat.c:1306`); root entries 224 (off 17, `mformat.c:215`); total sectors 16-bit 2880 (off 19) and 32-bit 0 (off 32) because total <= 65535 and hidden <= 65535 (`mformat.c:63-66`); media 0xf0 (off 21, table row); FAT length 9 (off 22, `mformat.c:1371`); sectors per track 18 (off 24); heads 2 (off 26); hidden sectors 0 (off 28). BPB4 block at off 36: drive 0x00 (descr != 0xf8, `mformat.c:1389`), reserved 0, signature 0x29 (`mformat.c:1391`), serial at off 39 (random `lrand48()` unless `-N`, `mformat.c:1393-1397`; value `unobserved`), label at off 43 `NO NAME    ` (`mformat.c:1398-1402`), type `FAT12   ` at off 54 (`mformat.c:1403-1404`). Boot program: 47 bytes (`mformat.c:150-155`) at bytes 62-108, word at byte 82 = 86 (`mformat.c:171`). A fake partition entry at 0x1be (`partTable[1]` of base 0x1ae, `mformat.c:1333-1344`, only when the device has no `partition`): `setBeginEnd(begin 0, end heads*sectors*tracks = 2880, heads 2, sectors 18, active 1, type 0, fat_bits 12)` (`mpartition.c:65-114, 125-133`): boot flag 0x80, start CHS 0/0/1, start_sect 0, nr_sects 2880, end cyl 79 head 1 sector 18, type 0x01. Signature 55 AA at 510 (`mformat.c:1308`).
- FAT (`fat.c:496-545 zero_fat`): both copies written sector by sector, zero except the first sector of each copy: bytes `f0 ff ff` (entry 0 = 0xFF0, entry 1 = 0xFFF).
- Root directory: 14 zero sectors (`mformat.c:203-205`); a label entry only with `-v` (`mformat.c:208-209`).

## base: mformat -F (FAT32 image)
FAT32 when `-F` is given (`mformat.c:1013-1015`; `calc_fs_parameters` sets fat_bits 32 and exits 1 if the device says another fat_bits, `mformat.c:573-580`) or when the size search reaches 32 bits (`mformat.c:751-759`). Geometry for a plain image is `unobserved` (see total sectors); the numbers below follow from the code for any given geometry.
- Parameters: `getOldDosByParams` is skipped (`mformat.c:583`, fat_bits 32). Media 0xf8 if hidden != 0 or `tot_sectors % (sectors*heads) != 0`, else 0xf0 (`mformat.c:604-607`). Cluster size starts at 8 (`mformat.c:618-619`), 16/32/64 from 8/16/32 GiB when neither `-c` nor `-L` is given (`mformat.c:673-676`). fat_start 32 unless `-R` (`mformat.c:647-648`); dir_len 0 (`mformat.c:654`). `try_cluster_size` for 32 bits wants `FAT16 (0xfff5) <= num_clus < FAT32` (`mformat.c:432-435`); too few clusters: cluster size is halved while allowed (`mformat.c:697-703`), then with `-F` the loop breaks and accepts (`mformat.c:705-706`), so `-F` can yield a FAT32 volume below 65525 clusters (`unobserved` for the exact bound; not run). Errors exit 1: "Too few clusters for N bit fat", "Too many clusters" (`mformat.c:1319-1330`).
- `fat32_specific_init` (`mformat.c:361-382`): backupBoot defaults to fat_start-1 when fat_start <= 6, else 6; fat_start < 3 -> exit 1; fat_start <= backupBoot -> message and backupBoot = 0.
- Boot sector: as the floppy except FAT length word (off 22) = 0 and 32-bit FAT length at off 36 (`mformat.c:1348-1349`); ext flags 0 at off 40 (`mformat.c:1354`, mirrored, FAT 0 active); FS version `-I` (default 0) at off 42; root cluster 2 at off 44 (`mformat.c:1360`); FSInfo sector 1 at off 48 (`mformat.c:1363`); backup boot sector at off 50 (default 6); reserved 12 bytes 0; BPB4 block at off 64: drive 0x80 when media 0xf8 (`mformat.c:1389`), 0x29 at 66, serial at 67, label at 71, `FAT32   ` at 82; root entries word 0 (`mformat.c:212-213`); boot program at 90, jump `eb 58 90` (90-2 = 88). Partition entry type 0x0C (`mpartition.c:121-124`).
- FAT copies (`fat.c:496-545`): entry 0 = `media ff ff 0f` (0x0FFFFFxx), entry 1 = `ff ff ff ff` (0xFFFFFFFF, not 0x0FFFFFFF). Root cluster 2: `format_root` writes `cluster_size` zero sectors and `fatAllocate(2, end_fat 0x0FFFFFFF)` (`mformat.c:196-205`, `fat.c:801-806`); the change reaches every FAT copy at flush.
- FSInfo (sector 1) written by `fat_write` at flush (`fat.c:465-484`): signature1 0x41615252 at 0, signature2 0x61417272 at 484, free count at 488 = num_clus-1 (`freeSpace` set to num_clus at `mformat.c:1439`, minus 1 by the root allocation), next-free at 492 = 2 (`Fs->last = 2`, `mformat.c:1440`), signature3 0xAA55 at 510, filler left as read (zero). Written because the root allocation set `fat_dirty` (`fat.c:229, 427`).
- Backup: only the boot sector is copied, to sector `backupBoot` (`mformat.c:1456-1463`); there is no backup FSInfo (sector 7 stays zero).
- Label: boot label from `-v` else `NO NAME    `; root label entry only with `-v`.

## mformat:-C
Creates the image (`O_CREAT|O_TRUNC`) and writes a zero sector at the last sector (`mformat.c:1068-1070, 1268-1278`). Without `-C` the open is `O_RDWR` and a test read of sector 0 must succeed, else the device is skipped (`mformat.c:1236-1251`).

## mformat:-f
Size in KiB -> geometry through `old_dos.c:7-18` (180, 360, 160, 320, 720, 1200, 1440, 2880, 640, 320, 360 KiB). Not in the table -> "Bad size", exit 1 (`mformat.c:970-979`). The row also fixes dir_len, cluster size and fat_len unless `-r`, `-c`, `-R` or `-L` are given: `getOldDosByParams` needs a nonzero dir_len or cluster size to equal the row (`old_dos.c:46-62`) and needs fat_start 0 or 1 (`mformat.c:583-585`). Media by row: 0xfc, 0xfd, 0xfe, 0xff, 0xf9 (720K), 0xf9 (1200K), 0xf0, 0xf0, 0xfb, 0xfa, 0xf8.

## mformat:-1
Sets heads to 1 (`mformat.c:959-961`); with `-4`/`-8` it selects an `old_dos` row (e.g. 40/9/1 = 180 KiB, media 0xfc).

## mformat:-4
9 sectors per track, 40 tracks (`mformat.c:962-965`); with the heads default or `-1` it selects an `old_dos` row.

## mformat:-8
8 sectors per track, 40 tracks (`mformat.c:966-969`).

## mformat:-t
Tracks (`mformat.c:980-983`); refused with `-T`.

## mformat:-n
Sectors per track (`-s` is the same, `mformat.c:988-992`).

## mformat:-h
Heads (`mformat.c:1108-1110`).

## mformat:-T
Total sectors, `parseSize` (`mformat.c:984-986`); unit `unobserved`; refused with `-t` (`mformat.c:1146-1149`).

## mformat:-v
Label (`-l` same), cut to `VBUFSIZE-1` (`mformat.c:993-997`). Boot label: `label_name_pc` (case kept; characters `^+=/[]:,?*\<>|".` become `~`, `mlabel.c:54-63, 76-80`), padded to 11 (`mformat.c:1398-1402`). Root label entry: `format_root` -> `mwrite_one(labelit)` with `label_name_uc` (upper-case, `mlabel.c:70-74`), attribute 0x08, cluster 0, size 0, date/time now (`mlabel.c:82-93`, `directory.c:97-127`), only if `label[0]` (`mformat.c:180-209`). So boot label keeps lower case while the root entry is upper case. Over 11 characters: cut at 11, mangled set (`mlabel.c:39-44`).

## mformat:-N
Serial in hex (`mformat.c:1060-1063`), stored at boot off 39 (FAT32 off 67) (`mformat.c:1397`). Without `-N`: `lrand48()` after `init_random()` (`mformat.c:1393-1396`), value `unobserved`.

## mformat:-a
Atari serial: banner byte 4 = 0 and bytes 5-7 random (`mformat.c:1417-1422`); `init_random()` also runs when `-N` is given (`mformat.c:1393`). Random bytes `unobserved`.

## mformat:-c
`Fs->cluster_size = atou8` (`mformat.c:1081-1083`); cluster size becomes fixed (`mformat.c:565`), only FAT bits and FAT length are searched. No power-of-two check in the code read (`unobserved` result for other values). Too many clusters for the type -> exit "Too many clusters for N bit FAT" (`mformat.c:1323-1326`) unless fat_bits is open and the type is raised (`mformat.c:742-759`).

## mformat:-r
`dir_len = strtou16` is the root directory size in SECTORS (`mformat.c:1085-1087`); entries written = dir_len * (sector_size/32) (`mformat.c:215-216`). For FAT32 forced 0 (`mformat.c:653-654`, `212-213`). A nonzero value that differs from the `old_dos` row stops the row from matching (`old_dos.c:52-53`) and the generic search runs.

## mformat:-L
`fat_len = strtoui` sectors per FAT (`mformat.c:1088-1090`); fat_len becomes fixed (`mformat.c:567`); clusters must fit (`mformat.c:466-474`, return 2), else "Too many clusters for fat length" exit 1 (`mformat.c:1327-1330`). FAT32 writes it at off 36 (`mformat.c:1349`).

## mformat:-R
`fat_start = atou16` reserved sectors (`mformat.c:1105-1107`); fixed, so the `old_dos` row only matches when it is 1 (`mformat.c:583-584`); FAT32 needs >= 3 (`mformat.c:371-375`).

## mformat:-d
`num_fat = atou8` (`mformat.c:1111-1113`), boot off 16 (`mformat.c:1306`). `-d 0` is not checked (`unobserved`).

## mformat:-m
Media byte (`strtou8` base 0, then 16, `mformat.c:1114-1123`); overrides the table/derived value after the size search (`mformat.c:1382-1383`) and is the first FAT byte (`zero_fat(Fs, boot.boot.descr)`, `mformat.c:1438`); it also selects the drive byte 0x80 when 0xf8 (`mformat.c:1389`). No check against geometry.

## mformat:-b
BIOS drive number at boot off 36 (FAT32 off 64) (`mformat.c:1007-1010, 1384-1385`); without it 0x80 if media 0xf8 else 0 (`mformat.c:1386-1389`).

## mformat:-H
Hidden sectors (`mformat.c:1072-1075, 1173-1174`): a 16-bit word when total and hidden <= 65535, else 32-bit with the 32-bit total at off 32 (`mformat.c:63-71`). Nonzero hidden makes media 0xf8 in the generic path (`mformat.c:604`).

## mformat:-I
FAT32 version word at off 42 (`mformat.c:1077-1079, 1357`); FAT12/16 never writes it.

## mformat:-K
FAT32 backup boot location (`mformat.c:1098-1104`): value < 2 -> exit "Backupboot must be greater than 2". Kept by `fat32_specific_init` when nonzero (`mformat.c:364`); if fat_start <= value it is reset to 0 (`mformat.c:377-381`) and the backup write at `mformat.c:1456-1462` still runs (only 0xFFFF skips it), so sector 0 is written twice.

## mformat:-S
Sector size code `atou8|0x80`, size = `128 << (code & 0x7f)` (`mformat.c:1018-1026, 810`); >= 6 refused.

## mformat:-M
Soft sector size, only 512, 1024, 2048, 4096 (`mformat.c:1049-1058`, `SET_INT` at `mformat.c:813`).

## mformat:-B
Boot sector template: `blocksize` bytes read from the file into `boot` (`mformat.c:1281-1297`), `keepBoot = 1`; short file -> exit 1. Sector not zeroed (`mformat.c:1298`); jump, OEM, boot code and signature are kept (`mformat.c:136, 1307-1308, 1424`); fake partition entry not written (`mformat.c:1333`); BPB fields, serial, label, type string are still overwritten (`mformat.c:1306-1415`). Drive byte kept unless `-b` (`mformat.c:1386`).

## mformat:-k
`keepBoot = 1` without a file (`mformat.c:1095-1097`): the existing boot sector is read from the image (`mformat.c:1236-1239`, not with `-C`; with `-C` the buffer is zero, `mformat.c:1274`); jump, OEM, boot code, partition area kept; BPB rewritten.

## mformat:-X
XDF only when built with `USE_XDF` (`mformat.c:1028-1032`); refused with `-C` (`mformat.c:1152-1155`). Not traced (`unobserved`).

## mformat:-2
2M format (`mformat.c:1034-1037`, `73-134`): OEM `2M-STV04`, extra boot fields, jump `eb 80 90` (`mformat.c:1429-1433`), `num_fat` forced to 1 after the boot sector holds the earlier value (`mformat.c:1306, 1434-1435`). Not traced further.

## mformat:-3
`use_2m = 0x80` (`mformat.c:1038-1040`), same 2M path. Not traced further.

## mformat:parameter rules
- FAT type: `-F` gives 32; otherwise the cluster count decides (`fat.c:592-604 set_fat`: < 0xff5 -> 12, < 0xfff5 -> 16, else 32; a 32-bit length field means FAT32 regardless, `fat.c:593-596`). The search raises bits when cluster size reaches 8 (FAT12) or 64 (FAT16) (`mformat.c:742-759`); FAT16 needs >= 4096 clusters, FAT12 needs >= 1 (`mformat.c:424-435`); padding of reserved, FAT or root sectors makes an in-between size fit the lower type (`mformat.c:481-536`).
- FAT length: `mformat.c:229-315 calc_fat_len`.
- Cluster size search: from 1, doubling to 128 (`mformat.c:762-766`); FAT32 from 8.
- Root sectors by size: 4 (< 1200 sectors, 1 head), 7 (< 1200), 14 (<= 3840), 15 (<= 7680), else 32 (`mformat.c:626-641`); double-sided small disks start with cluster size 2 (`mformat.c:615-617`).
- OEM name is `MTOO4050` unless `-a`, `-B`, `-k`, 2M; no option sets it.
- Not written by mformat: a dirty flag (boot state byte is 0, `mformat.c:1390`), FAT entry 1 state bits, a backup FSInfo.

## short names: how mtools makes them from long names
Path: `mwrite_one` -> `mt_mwrite_one` (`mk_direntry.c:534-645`) -> `convert_to_shortname` with `dos_name` (`mk_direntry.c:40-51`, `file_name.c:101-144`) -> `get_slots` (`mk_direntry.c:341-482`) -> `write_slots` (`mk_direntry.c:485-519`) -> `write_vfat` (`vfat.c:288-355`).
- `dos_name`: path and drive removed; leading dots and spaces skipped, mangled = 3 (`file_name.c:122-126`); last `.` splits base and extension (`file_name.c:128`). `TranslateToDos` (`file_name.c:53-93`): base limit 8, extension limit 3; longer part sets mangled |= 3 (`charsetConv.c:457-458`); spaces and dots inside dropped with mangled |= 3 (`file_name.c:67-70`); control characters become `_` with |= 3 (`file_name.c:72-75`); letters upper-cased; mixed case inside one part sets |= 1 unless `MTOOLS_NO_VFAT` (`file_name.c:78, 84`); characters not in the code page set |= 1 (`charsetConv.c:209, 229, 318`).
- Bits: `mangled & 1` = long name entry needed; `mangled & 2` = short name rewritten with a numeric tail (`file_name.c:135-136`). When the result is 0: an all-lower-case base sets BASECASE 0x08 and an all-lower-case extension EXTCASE 0x10 in the case byte (`file_name.c:138-143`, stored at `mk_direntry.c:504`, byte 12); no LFN slots.
- Tail (`vfat.c:77-162 autorename`, via `autorename_short`, `vfat.c:154-157`): called with bump 0 when mangled & 2 (`file_name.c:135-136`). Illegal short characters `;+=[]',"*\<>/?:|` become `_` (`vfat.c:64, 90-94`). The `~N` goes after at most the first 6 characters of the base (`limit-2`, `vfat.c:115-122`) or after the whole base when shorter. `mtools_numeric_tail` defaults to 1 (`config.c:63`, `MTOOLS_NAME_NUMERIC_TAIL`), so `~1` is written on the first name (`vfat.c:142`); with 0 a tail appears only from sequence 2. Extension: first 3 characters, upper case.
- Short name collision: action `NAMEMATCH_AUTORENAME` is the default for the short name (`mk_direntry.c:679`), `autorename_short(dosname, 1)` bumps `~N` (`mk_direntry.c:282-293`); digits widen after a run of nines (`vfat.c:132-139`); above 999999 it restarts (`vfat.c:126-131`). No hash after N collisions; the linux driver (`fs/fat/namei_vfat.c`) hashes after a few collisions: difference, linux side `unobserved` here.
- Refusals and renames: a name of only dots/spaces, or a device name (CON, AUX, PRN, NUL, COM1-4, LPT1-4) is renamed or skipped (`mk_direntry.c:319-339, 361-367`); no default and no tty -> skip (`mk_direntry.c:151-154`). A first byte 0xE5 is stored as 0x05 (`mk_direntry.c:48-49`).
- LFN needed when `use_longname & 1` (`mk_direntry.c:582-590`): slots = 1 + ceil(len/13) entries (`vfat.c:779-783`); else a short entry only (`mk_direntry.c:511-513`). A separate short name that differs from the long name also sets |= 1 (`mk_direntry.c:585-586`).
- Times: `mk_entry` writes creation = write = now (local time), access date = today, ctime_ms 0 (`directory.c:97-127`).

## check: LFN checksum
`sum_shortname` (`vfat.c:245-255`): rotate-right and add over the 11 raw bytes (name + extension, spaces included). Computed on `dosname` after the tail and the 0x05 substitution (`vfat.c:313`, `mk_direntry.c:48`). On read `check_vfat` drops the long name when the sum differs or a slot of the set is missing (`vfat.c:263-286, 515-517`); slot order does not matter (`vfat.c:405-417`).

## check: LFN slots
`write_vfat` (`vfat.c:288-355`): `num_vses = ceil(wlen/13)` (`vfat.c:321`); slots written highest ordinal first at increasing positions, highest ordinal has bit 0x40 (`vfat.c:322-331, 338-339`), short entry last (`vfat.c:353`). Each slot: attribute 0x0f, type byte 0, first cluster 0, checksum (`vfat.c:311-313`); characters 5 + 6 + 2 at offsets 1, 14, 28 (`vfat.c:35-50`). Terminator (`vfat.c:171-196`): one 0x0000 after the name, then 0xFFFF to the end of the slot; for a length that is a multiple of 13 the code writes no terminator in the loop (the loop reads the buffer position after the last character only when the slot is not full; `unobserved` whether `wlongname` holds a NUL there to be copied: the slot loop covers only 13*num characters). Over `MAX_VNAMELEN` -> "Name too long", file skipped (`vfat.c:812-816`). Characters above 0xFFFF are truncated, no surrogate pairs (`vfat.c:180-182`). Long-name illegals `"*\<>/?:|` and 0x05 (`vfat.c:65`) -> renamed (`mk_direntry.c:365-367`).
Slots: contiguous gap needed (`vfat.c:757-771`); a full non-root directory grows by one zeroed cluster (`mk_direntry.c:614-629`, `directory.c:51-75`); a full FAT12/16 root -> "No directory slots" (`vfat.c:904-908`).

## check: short name case bits
Write: 0x08 and/or 0x10 only for an unmangled all-lower-case part (`file_name.c:138-143`, `mk_direntry.c:504`). Read: `unix_name` lower-cases base for 0x08 and extension for 0x10 (`file_name.c:154-193`); `MTOOLS_IGNORE_SHORT_CASE` treats a zero case byte as both set (`file_name.c:167-168`). Mixed case (`Hello.txt`) gives an upper-case short name, case byte 0, with an LFN.

## mlabel
Path: `mlabel()` (`mlabel.c:106`) -> `open_root_dir` -> `vfat_lookup(ACCEPT_LABEL|MATCH_ANY)` finds the old label (`mlabel.c:219-222`) -> wipe it -> `mwrite_one(labelit)` -> boot sector rewrite. Options `i:vcsnN:h` (`mlabel.c:143`).
- Guards: label > 11 characters -> "New label too long", exit 1 (`mlabel.c:257-261`); `-c` with a label -> exit 1 (`mlabel.c:203-207`); nothing given -> interactive prompt (`mlabel.c:198-199`); `-s` or no new label opens read only (`mlabel.c:200-212`).
- Root entry: an existing label has attr 0 then `wipeEntry` (first byte 0xE5) (`mlabel.c:263-272`); a new one: `label_name_uc`, attr 0x08, cluster 0, size 0, time now (`mlabel.c:82-93`) in the first free root slot (`mlabel.c:274-278`); no LFN slots, the illegal-character check is skipped for labels (`mk_direntry.c:372`).
- Boot sector: label written (`label_name_pc`, case kept) at the label block (off 43 FAT12/16, off 71 FAT32; chosen by `fatlen != 0`, `mlabel.c:287-291, 293-310`) only if media >= 0xf0 AND BPB signature 0x28 or 0x29 (`mlabel.c:304`, `msdos.h:133`); else only the root entry changes. `-c`: boot label `NO NAME    ` (`mlabel.c:297-298`) and the root entry is removed. Serial (`-n`, `-N`): same condition (`mlabel.c:312-317`).
- The whole `sizeof(boot)` = 4096 bytes (read at `mlabel.c:283`) is written back at offset 0 (`mlabel.c:320`) and, for FAT32, at `backupBoot * secsiz` (`mlabel.c:322-326`): with backup 0 sector 0 is written again; with 6, sectors 0-7 are copied to 6-13, so FSInfo (sector 1) lands at sector 7. The FAT copies, FSInfo counters and the backup FSInfo are not updated by mlabel itself.
- Result: both places are written; they can differ in case.

## mattrib
`mattrib()` (`mattrib.c:161`): `+x`/`-x` for a h r s (`ATTR_ARCHIVE` 0x20, HIDDEN 0x02, READONLY 0x01, SYSTEM 0x04, `mattrib.c:144-158`). `attrib_file` (`mattrib.c:33-43`): `attr = (attr & remove) | add`, written with `dir_write` -> `low_level_dir_write` of the 32-byte short entry (`vfat.c:357-381`, `directory.c:78-83`); LFN slots not touched. `remove` starts 0xff and clears only the named bits (`mattrib.c:172-174, 220`), so directory and volume bits stay. A root-directory entry is silently left unchanged (`mattrib.c:37-41`). Lookup `ACCEPT_PLAIN|ACCEPT_DIR` (`mattrib.c:253`): a label entry is never matched. `-/` recurses. A bare `-h` (hidden) also sets `wantUsage` (`mattrib.c:185-189`).

## operation: mmd (subdirectory creation)
`makeit` (`mmd.c:57-100`): entry attr 0x10 with start cluster 1, then the first cluster is allocated on first access of the new directory stream; `..` gets the parent's first cluster, 0 when the parent is the root, also on FAT32 (`mmd.c:83-87`); `.` gets the directory's own cluster; both through `mk_entry_from_base` with case byte 0, time `arg->mtime`, size 0 (`directory.c:134-145`). The chain end is `end_fat` (`file.c:305`).

## operation: cluster allocation, chain ends, FSInfo, FAT copies
- Allocation: `get_next_free_cluster` (`fat.c:820-858`) starts after `Fs->last` (previous allocation, or the FSInfo hint read at open, `fat.c:719`), wraps to cluster 2; returns 1 when full ("No free cluster"); `Fs->last` is MAX32 when unknown, then it starts at 2 (`fat.c:824-829`). So a file after a deletion is not put in the lowest free cluster. `getfreeMinClusters` is checked first ("Disk full", `fat.c:926-982`).
- First cluster: `normal_map` allocates with `fatAllocate(…, end_fat)` (`file.c:292-306`); growth uses `fatAppend`: old last = new, new = `end_fat` (`file.c:335-343`, `fat.c:783-789`). `end_fat` is 0xFFF, 0xFFFF, 0x0FFFFFFF (`fat.c set_fat12/16/32`, around lines 547-590); `last_fat` 0xFF6, 0xFFF6, 0x0FFFFFF6. No other EOC form is written.
- Free: `fat_free` follows the chain writing 0 (`fat_free.c:20-40`, `fat.c:792-797`), stops at a value >= `last_fat`; first cluster 0 is skipped (`fat_free.c:25-26`). Data clusters are not zeroed.
- FAT copies: `fat_write` writes every dirty sector to all `num_fat` copies (`fat.c:427-463`); `fatWriteSector` skips copies > 0 when `writeAllFats` is 0 (`fat.c:147-149`). `writeAllFats` is 1 for FAT12/16 (`fat.c:730`) and `!(extFlags & 0x80)` for FAT32 (`fat.c:702`); the primary copy read is `extFlags & 0xf` (`fat.c:703`). With `fat_error` set, only one copy is written (`fat.c:431-433`).
- FSInfo: rewritten at each flush of a dirty FAT on FAT32 when `infoSectorLoc` is neither 0 nor MAX32 (`fat.c:465-484`): signatures, `pos` = `Fs->last`, `count` = `Fs->freeSpace`. `freeSpace` is kept up to date only while known (not MAX32; known after `getfree` or from a valid FSInfo, `fat.c:718, 903-917`); `last` and `freeSpace` stay MAX32 (0xFFFFFFFF written) when the FSInfo was not valid at open (`fat.c:757-758, 716-717`). Backup FSInfo is never updated. No boot dirty flag and no FAT entry 1 bits are set or cleared by any mtools operation read here.
- Reader checks of mtools (`fat.c:660-695 check_media_type`, `check_fat`): refuses a volume when FAT byte 0 differs from the boot media (f9/f7 against f0 tolerated) or is < 0xf0, bytes 1-2 not 0xff, FAT16 byte 3 not 0xff, or the FAT is too short; `MTOOLS_SKIP_CHECK` turns this off.

## differences: forms mtools writes that the linux driver does not
- FAT32 entry 1 = 0xFFFFFFFF (`fat.c:512-518`); linux masks to 28 bits and does not read entry 1.
- Media byte 0xf0 for an aligned partitionless image and 0xf8 otherwise (`mformat.c:604-607`).
- Fake partition entry at 0x1be of the FAT boot sector (`mformat.c:1333-1344`); linux ignores bytes 446-509.
- A 47-byte boot program (`mformat.c:150-155`) that differs from dosfstools' message code.
- Root label upper-case, boot label case-preserving (`mlabel.c:70-80`); linux reads only the serial for `FAT_IOCTL_GET_VOLUME_ID`.
- FSInfo with mtools' own free count and hint, no backup FSInfo (`fat.c:465-484`); mlabel copies sectors 0-7 to the backup location (`mlabel.c:320-326`).
- Short names: always `~1` for a mangled name and no hash step (`vfat.c:142`); lower-case names use case bits with no LFN (`file_name.c:138-143`); mixed-case names get an LFN (`file_name.c:78-85`).
- Allocation continues after the last allocation (`fat.c:820-839`), unlike a lowest-free scan.
