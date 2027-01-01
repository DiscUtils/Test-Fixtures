# Trace: mkfs.fat (dosfstools v4.2)

Pointers: `M` = `dosfstools:src/mkfs.fat.c`, `D` = `dosfstools:src/device_info.c`, `C` = `dosfstools:src/common.c`, `CC` = `dosfstools:src/charconv.c`. Line numbers are v4.2.
Numbers for the bases were computed with `tmp/layout.py` (a model of M `establish_params` + `setup_tables`; its self-check recounts the data start and cluster count a second way and checks three source anchors). Sector = 512 bytes unless `-S`.

## flow: entry to write (all options)

- `main` (M:1467) parses options (getopt string `aAb:cCf:D:F:g:Ii:l:m:M:n:r:R:s:S:h:v` M:1507, long options M:1482-1489), then: device name = first operand (M:1834; none: "No device specified" usage, exit 1, M:1829); optional BLOCKS operand in 1024-byte blocks (M:1836); an extra operand is refused (M:1850). `-C` without BLOCKS: `die("Need intended size with -C.")` (M:1855). `-c` with `-l`: die (M:1858).
- Without `-C`: `check_mount`, then `open(O_EXCL|O_RDWR)`; failure exits 1 (M:1861-1868). The file is never resized; it must exist. With `-C`: `open(O_EXCL|O_RDWR|O_CREAT, 0666)`; an existing file is `die("file %s already exists")`; then `ftruncate(part_sector*sector_size + blocks*1024)` (M:1869-1881; `sector_size` is the `-S` value or 512 here). Image file length = `offset*S + BLOCKS*1024`.
- `get_device_info` (D:282): for a regular file `type = TYPE_FILE`, `partition = 0`, `size = st_size`; every other field stays "clueless": `sector_size = -1`, `geom_* = -1`, `has_children = -1` (D:295-300, D:56-63). So for an image file the logical sector size stays 512 (or `-S`), no geometry comes from the device, `hidden_sectors` is not taken from the device (M:626 needs `geom_start >= 0`), and `devinfo.size <= 0` is `die("unable to discover size")` (M:1886).
- `cblocks = (size - part_sector*sector_size)/1024`; `orphaned_sectors = remainder/sector_size` (M:1912-1913). A BLOCKS operand different from `cblocks` only prints "Warning: block count mismatch" and BLOCKS wins (M:1915-1920). `blocks` decides the filesystem size; `orphaned_sectors` are added back (M:786).
- `fill_mbr_partition == -1` (default, `--mbr=auto`) becomes 1 only if `type == TYPE_FIXED && partition == 0`, else 0 (M:1936-1941). A file is `TYPE_FILE`: **no MBR is filled for an image file unless `--mbr=y`**.
- Order: `establish_params` (M:522) -> `setup_tables` (M:654) -> optional `check_blocks`/`get_list_blocks` -> `write_tables` (M:1373) -> `fsync` -> exit 0 (M:1943-1960). Everything is built in memory first; a `die` before `write_tables` leaves the file as created (a `-C` file stays zero-filled at full length).
- `write_tables` writes, in order (M:1373-1421): `reserved_sectors` zero sectors from sector 0 (M:1383); the boot sector, 512 bytes (M:1387); FAT32 only: FSInfo 512 bytes at sector `info_sector` (M:1390), and if `backup_boot != 0` the boot sector copy at `backup_boot` and a FSInfo copy at `backup_boot + info_sector` when that is `< reserved_sectors` (M:1392-1400); every FAT copy from sector `reserved_sectors`, `fat_length` sectors each (M:1404-1411); the root directory right after the last FAT (FAT12/16: `RootEntCnt*32` bytes; FAT32: one cluster `cluster_size*S` bytes; M:1414, size M:1273). **The data area is never written**: bytes from the data start on stay what the file had (zero for a `-C` file).
- All positions are shifted by `part_sector*sector_size` bytes (`seekto`, M:1359-1364).

## mkfs.fat:-C

- M:1535 sets `create`. Guards in `flow`: BLOCKS required, file must not exist, length = `offset*S + BLOCKS*1024` (M:1879). The file is zero-filled (sparse) before the format.

## mkfs.fat:-F

- M:1560: only `12`, `16`, `32` (`strtol` base 0; else "Bad FAT type" + usage, exit 1). Sets `size_fat` and `size_fat_by_user`.
- Default when absent: `establish_params` sets `size_fat = 32` if `info->size >= 512*1024*1024` (M:604-608; size of the file/device in bytes); else `size_fat` stays 0 and `setup_tables` picks `(clust16 > clust12) ? 16 : 12` (M:917-921), where `clustNN` is 0 when that type is impossible for the cluster size tried.
- Type limits (constants M:97-112): FAT12 needs `clust12 <= maxclust12 = min(fatlen*2*S/3, 4084)` (M:840-850); FAT16 needs `4087 <= clust16 <= min(fatlen*S/2, 65524)` (M:860-877; 4085 and 4086 clusters are never produced); FAT32 needs `clust32 <= min(fatlen*S/4, 268435446)` and `>= 65525` **unless `-F 32` was given** (M:887-904); with `-F 32` and fewer clusters only "WARNING: Number of clusters for 32 bit FAT is less then suggested minimum." (M:939-940).
- Cluster-size loop (M:821-912): start at the initial `bs.cluster_size` (4; or the floppy table value; or the FAT32 table; or `-s`); stop at the first size where the requested type (`-F`, or 12 or 16 when absent) has a nonzero count; otherwise double (it is `uint8_t`, so it ends at 0 after 128; the loop bound is 128, or the `-s` value so that `-s` tries exactly one size). No size works -> `cluster_count == 0` -> `die("Not enough or too many clusters for filesystem - try less or more sectors per cluster")` with `-s`, else `die("Attempting to create a too small or a too large filesystem")` (M:1196-1201). E.g. `-F 16` on 1440 KiB (at most ~2847 clusters, below 4087 at every size) is refused.
- FAT32 cluster-size table (when `size_fat == 32`, `sectors = info->size/sector_size`, M:619-623): `> 32 Gi/512` sectors (>32 GiB) 64; `> 16 GiB` 32; `> 8 GiB` 16; `> 260*1024*2` sectors (>260 MiB) 8; else 1. FAT12/16 start at 4 (floppy sizes: see `base: mkfs.fat -F 12, 1440 KiB`).
- Writes: type string `"FAT12   "`, `"FAT16   "`, `"FAT32   "` in the boot sector (M:928, 935, 945), `FATSz16` for 12/16 or `FATSz16 = 0` + `FATSz32` for 32 (M:927, 934, 943-944), `RootEntCnt = 0` for 32 (M:946), reserved 32, FSInfo, backup boot sector, entry 2 EOF in the FAT.
- **unobserved**: the exact cluster size the loop settles on for `-F 12` on images far above 4084 clusters (e.g. 64 MiB); it is the loop's result, not computed here.

## mkfs.fat:-s

- M:1737: only 1, 2, 4, 8, 16, 32, 64, 128 (else "Bad number of sectors per cluster", exit 1). `sectors_per_cluster`; applied to `bs.cluster_size` (M:673, 815-816) and as `maxclustsize`, so one size is tried; if the (auto) type has no valid cluster count at that size: die (M:1196-1198). It overrides the floppy-table and FAT32-table sizes. Atari: `-s` else 2 (M:980).
- The alignment of reserved sectors, FAT length and root region is to this size (see `mkfs.fat:-a`), so the data start depends on `-s`.

## mkfs.fat:-a

- M:1515 `align_structures = FALSE`. Default TRUE, but forced FALSE when `num_sectors <= 8192` (M:808-813; 4 MiB or less with 512-byte sectors).
- With alignment (`align_object`, M:644: round up to the cluster size): reserved sector count (M:954), each FAT length (M:835, 855, 882), the root sector count inside the sizing (M:825), and the final root entry count `align_object(root_dir_sectors, cluster_size) * (S/32)` (M:957-961). Also trims `num_sectors` down to a multiple of `secs_track` (M:790-793; skipped by `-a` and Atari; this trim happens **before** the tiny-size test, so floppy images are trimmed too).
- Without alignment `reserved_sectors` stays 1 (FAT12/16), 32 (FAT32) or the `-R` value; FATs and root are packed.

## mkfs.fat:-A

- M:1511 toggles `atari_format` (default set only on m68k Atari via `check_atari`, C:273 under `CONF_CHECK_ATARI`; not on this host). `--variant=atari` sets it, `--variant=standard` clears it (M:1789; else "Unknown variant", exit 1).
- Atari branch: OEM `"kdosf"` + volume ID low 24 bits at OEM bytes 5-7 (M:670, 696-698); jump `60 1c` + `'m'` (M:669, 754); no ext boot signature, boot label, type string, boot code, and **no `55 AA`** (M:731-755, 1194); `hidden` 16-bit for FAT12/16, `die` above 0xffff (M:772-778); cluster size 2 unless `-s` (M:980); type if not `-F`: 12 when `num_sectors` is 1440, 2400, 2880 or 5760, else 16 (M:970-972); sector size doubled until `num_sectors <= 65531` unless `-S` was given (M:981-986; the entry-limit loop M:992-1031 may double more, `die` with `-S`); `num_sectors >= 65531` dies (M:1176); FAT32 `FAT_EOF = 0x0fffffff` (M:93). The standard sizing code (M:795-961) is not used.

## mkfs.fat:-b

- M:1519: 0..0xffff (else "Bad location for backup boot sector", exit 1). Sets `backup_boot`, `backup_boot_set`. FAT32 only: the field is written in the FAT32 branch (M:1145-1172) only; on FAT12/16 it is silently ignored.
- Default (M:1154-1160): 6 if `reserved >= 7 && info_sector != 6`; else `reserved-2` if `reserved >= 3 + info_sector` and `info_sector` is not `reserved-2`/`reserved-1`; else `reserved-1` if `reserved >= 3 && info_sector != reserved-1`; else 0. With 32 reserved sectors: 6; `-R 4`: 2; `-R 2`: 0.
- Guards (nonzero value, M:1161-1166): equal to the FSInfo sector -> `die("Backup boot sector must not be same as info sector (%d)")`; `>= reserved_sectors` (after alignment) -> `die("Backup boot sector must be a reserved sector")`. `-b 0` is allowed: field 0, no copies (M:1392).
- Writes: `BPB_BkBootSec` (offset 50), a copy of the whole 512-byte boot sector at `backup_boot*S` (same in-memory `bs`, so equal to sector 0), and a FSInfo copy at `(backup_boot + info_sector)*S` if that is `< reserved_sectors` (M:1392-1400).

## mkfs.fat:-c

- M:1530 sets `check`, `malloc_entire_fat`. `check_blocks` (M:392) reads the target in 1024-byte blocks from 0 to `blocks`; an unreadable block marks its sectors bad through `mark_sector_bad` -> `mark_FAT_sector(sector, FAT_BAD)` -> `mark_FAT_cluster` (`0x0ffffff7` masked to the entry width: `0xFF7`, `0xFFF7`, `0x0FFFFFF7`; M:341-350); a bad block before the data start: `die("bad blocks before data-area: cannot make fs")` (M:418). On a regular file every read succeeds, so nothing is marked and `-c` changes nothing. Runs after `setup_tables`, before `write_tables` (M:1948). Incompatible with `-l`. **unobserved**: behaviour on a file shorter than BLOCKS (not needed).

## mkfs.fat:-l

- M:1622 sets `listfile`, `malloc_entire_fat`. `get_list_blocks` (M:434): one decimal block number per line (blank lines skipped); a bad number or trailing garbage dies ("Error in bad blocks file"); each block = 2 sectors; a sector before `start_data_sector` or at/after `num_sectors` dies (M:489-499); each is marked `FAT_BAD` in the in-memory FAT (cluster = `(sector - start_data_sector)/cluster_size/(S/512) + 2`, M:343); prints "N bad block(s)". Unopenable list: `die("Can't open file of bad blocks")` (M:446). Writes only FAT entries `FAT_BAD` (in every FAT copy); the cluster's data is untouched.

## mkfs.fat:-D

- M:1539: 0..0xFF (else "Bad drive number", exit 1). Written to the drive number byte (M:684-685): FAT12/16 offset 36, FAT32 offset 64. Default 0x80 if the final media byte is 0xF8, else 0 (M:679-682; evaluated after `-M`).

## mkfs.fat:-f

- M:1550: 1..4 (else "Bad number of FATs", exit 1). `nr_fats` -> `BPB_NumFATs` (offset 16, M:769), the sizing formulas (M:830-886) and the number of FAT copies written (M:1405). FAT32: `BPB_ExtFlags` is written 0 (M:1147) whatever `-f` is.

## mkfs.fat:-g

- M:1571: `HEADS/SECTORS`, both 1..65535 (else "Bad format of geometry", exit 1). Written to `bs.heads` (offset 26) and `bs.secs_track` (offset 24) (M:1578, 1584); `establish_params` fills them only when still 0 (M:632-635), so `-g` beats the table and the floppy defaults. **Side effect:** `num_sectors` is cut to a multiple of `secs_track` (M:790-793) unless `-a`/Atari.
- Default for a file (M:534-557): `total_sectors <= 524288`: heads 2 if `<= 32768`, 4 if `<= 65536`, 8 if `<= 262144`, else 16; sectors/track 16 if `<= 4096` else 32; above that sectors/track 63 and heads 16/32/64/128/255 by `<= 16*63*1024`, `32*63*1024`, `64*63*1024`, `128*63*1024`. The floppy table overrides (1440 KiB: 18 spt, 2 heads).

## mkfs.fat:-h

- M:1587: 0..0xFFFFFFFF (else "Bad number of hidden sectors", exit 1). Written to `BPB_HiddSec` (offset 28, 32-bit, M:770-771; Atari FAT12/16: 16-bit, M:772-778). Without `-h` the value is 0 for an image file (`geom_start = -1`, M:626, D:61); `--offset` does not feed it.

## mkfs.fat:-H

- The code has no `-H` (getopt string M:1507). `-h` is hidden sectors.

## mkfs.fat:-i

- M:1602: hexadecimal (`strtoll` base 16), 0..0xFFFFFFFF (else "Volume ID must be a hexadecimal number" / "does not fit in 32 bit", exit 1). Sets `volume_id`. Default: `generate_volume_id()` (C:298; `(tv_sec << 20) | tv_usec`), called at M:1502.
- Order rule: `--invariant` assigns `volume_id = 0x1234abcd` at its position on the command line (M:1772), so a later `-i` wins and an earlier `-i` is overwritten.
- Written little-endian: FAT12/16 offset 39, FAT32 offset 67 (M:700-703); Atari: low 24 bits into OEM bytes 5-7 (M:696-698). `0x1234abcd` -> bytes `cd ab 34 12`.

## mkfs.fat:-I

- M:1598 `ignore_safety_checks`; its only use is M:1928 (block device with partitions dies unless `-I`). For an image file `has_children = -1`: no effect.

## mkfs.fat:-m

- M:1627: `-m FILE` or `-` (stdin). The text replaces the boot message in `dummy_boot_code` from index 29 (`MESSAGE_OFFSET`, M:213): CR and NUL ignored, LF becomes CR LF, TAB expands to 8 columns, NUL terminator, rest zero-filled to index 447 (M:1636-1677). Too long: stops at index 446 and prints "Warning: message too long; truncated" (M:1679). Unopenable file: `perror`, the default message stays (M:1629-1631).
- Written to the boot code area: FAT12/16 offset 62 (448 bytes, M:750); FAT32 offset 90, 420 bytes copied, last byte forced NUL, warning if byte 419 was nonzero (M:743-746); FAT32 also patches `boot_code[3..4]` to the message address `90 + 29 + 0x7c00 = 0x7c77` (M:741-748). The code before index 29 is unchanged. Not applied for Atari.

## mkfs.fat:-M

- M:1687: `0xF0` or `0xF8..0xFF` (else "FAT Media byte must either be between 0xF8 and 0xFF or be 0xF0", exit 1). `fat_media_byte` overrides `bs.media` (M:676-677): the boot sector media byte (offset 21) and the low byte of FAT entry 0 (`fat[0] = bs.media`, M:1265); also decides the default drive number.
- Default (M:526, 636): 0xF8; for `type != TYPE_FIXED` (true for an image file) and exact sizes: 360 KiB 0xFD, 720 KiB 0xF9, 1200 KiB 0xF9, 1440 KiB 0xF0, 2880 KiB 0xF0 (M:559-601). The match is on `info->size/1024`, the whole file size.

## mkfs.fat:-n

- M:1701 `volume_name`; default `"NO NAME    "` (M:73). `setup_tables` M:706-729: more than 11 characters -> `die("Label can be no longer than 11 characters")`; converted to the DOS code page (850; `local_string_to_dos_string`, CC:238; failure `die("Error when processing label")`); padded with spaces to 11; all spaces -> `NO NAME    `; `validate_volume_label` (C:324): lowercase -> warning only (the label is **not** upper-cased); byte < 0x20 -> die; any of `" * + , . / : ; < = > ? [ \ ] |` -> die; leading space -> die.
- Writes: boot sector label, 11 bytes (FAT12/16 offset 43, FAT32 offset 71; `NO NAME    ` when none) (M:732); and a root directory label entry in the first root slot **only if the label differs from `NO NAME    `** (M:1283-1316): name = label (`0xE5` first byte -> `0x05`), attr `0x08`, cluster 0, size 0, creation, write and access date/time all = label time, `ctime_cs` 0. With no `-n`, `-n "NO NAME"` or an all-space label there is no label entry in the root. Label time = `create_time` (now through `localtime`; with `--invariant` fixed through `gmtime`); a year outside 1980..2107 falls back to 1980-01-01 00:00:00 (M:1297-1308).
- Not written in the Atari boot sector (M:731).

## mkfs.fat:--codepage

- M:1705: decimal (else "Invalid codepage", exit 1); `set_dos_codepage` (CC:220 with iconv, CC:339 without). With iconv (`HAVE_ICONV`, CC:165) a code page iconv knows works; if it cannot be set up and the page is 850, the internal CP850 table is used ("Using internal CP850 conversion table", CC:209-212). Without iconv (CC:337-373) only 850 is accepted (else "Cannot initialize unsupported codepage", exit 1). Default 850 (charconv.h:28). It only changes how the label (`-n`) is encoded, in boot sector and root label entry. **unobserved**: which variant the build uses (compile-time).

## mkfs.fat:-r

- M:1716: 16..32768 (else "Bad number of root directory entries", exit 1). FAT12/16: `BPB_RootEntCnt` (offset 17) = value rounded to `align_object(cdiv(entries*32, S), cluster_size) * (S/32)` with alignment on (M:802, 957-961), exactly the value when alignment is off (a tiny image keeps `-r 100` as 100 entries = 7 sectors). Default 512; floppy defaults 112 (360/720 KiB), 224 (1200/1440/2880 KiB) (M:528, 567-599, 629-630).
- FAT32: ignored with "Warning: root directory entries specified with -r have no effect on FAT32" (M:690-692); `RootEntCnt = 0`.

## mkfs.fat:-R

- M:1727: 1..0xFFFF (else "Bad number of reserved sectors", exit 1). FAT32 with `< 2`: `die("On FAT32 at least 2 reserved sectors are needed.")` (M:763). Default 1 (FAT12/16), 32 (FAT32) (M:760-761). Rounded up to the cluster size when alignment is on (M:954); written to `BPB_RsvdSecCnt` (offset 14; final write M:955, earlier provisional M:766). The FAT32 backup/FSInfo defaults use the final value (M:1154-1160).

## mkfs.fat:-S

- M:1749: 512, 1024, ..., 32768 (else "Bad logical sector size", exit 1). `sector_size`, `sector_size_set`. For a file `devinfo.sector_size = -1`, so the value stands (M:1889-1900 apply to block devices only). `> 4096` prints a non-standard warning (M:1907). Written to `BPB_BytsPerSec` (offset 11, M:1139). All sector counts are in sectors of this size (`blocks*1024/S` sectors, M:786); the boot sector is 512 bytes at the start of an S-byte sector; the FSInfo buffer is S bytes but only 512 are written (M:1391). The bad-block code works in 512-byte units (M:343-344).

## mkfs.fat:-v

- M:1762 `verbose++`; only prints parameters (M:1214-1248) and, with `-vv`, the cluster-size trials. No effect on the image.

## mkfs.fat:--invariant

- M:1770: `invariant = 1`, `volume_id = 0x1234abcd`, `create_time = 1426325213` (2015-03-14 09:26:53 UTC). Uses: the volume ID (bytes `cd ab 34 12`); the label entry's time via `gmtime` (M:1290-1293): time field `0x4b5a`, date field `0x466e`, no time zone dependence; the MBR disk signature = `volume_id` (M:1077-1078). An explicit `-i` after `--invariant` replaces the ID. A root label entry exists only with `-n`.
- Everything else written is already deterministic (OEM name, boot code, FSInfo, FATs hold no times or random values).

## mkfs.fat:--mbr

- M:1776: `--mbr` / `--mbr=y|yes` fill; `n|no` no; `a|auto` auto (default); anything else "Unknown option for --mbr", exit 1. Auto fills only for `TYPE_FIXED` non-partition block devices (M:1936), so **an image file needs `--mbr=y`**.
- Writes inside sector 0 (no separate MBR sector; M:1045-1137): the last 70 bytes of the boot code area (offsets 440..509) are cleared; disk signature (4 bytes at 440) = existing signature read from the target if its sector 0 ends in `55 AA` (M:1069-1074; a fresh `-C` file has none), with `--invariant` = `volume_id`, else `generate_volume_id()` (M:1077-1080); bytes 444-445 zero; one partition entry at 446: status `0x80`, first CHS bytes `00 01 00`, type byte: `0x0E` (non-FAT32) or `0x0C` (FAT32) if `heads > 254 || secs_track > 63`; else `0x01` (FAT12, `< 65536` sectors), `0x04` (FAT16, `< 65536`), `0x06` (non-FAT32 and `< secs_track*heads*1024`), `0x0E`, `0x0C` (M:1098-1112); last CHS (M:1115-1124; `fe ff ff` when out of range); first LBA **0** (M:1127-1130); sector count `num_sectors` (M:1133-1136). The `55 AA` at 510 stays. A message that reaches into the cleared area is truncated with a warning (M:1060-1063).
- The boot sector thus doubles as an MBR whose partition starts at sector 0 (its own first sector); `--offset` does not change the LBA.

## mkfs.fat:--offset

- M:1800: `--offset=SECTOR` (base 0 number), 0..OFF_MAX (else "Bad number for offset" / "FAT offset must be between 0 and ...", exit 1). `part_sector`. All writes and the `-C` `ftruncate` shift by `part_sector*sector_size` bytes (M:1362, 1879); filesystem size = `(file size - offset*S)/1024` blocks (M:1912). Bytes before the offset are not touched. For a file `BPB_HiddSec` is **not** set from it (M:626); use `-h`. The "size less than the offset" check (M:1902) applies only when `devinfo.sector_size > 0` (block devices).

## mkfs.fat:--variant

- See `mkfs.fat:-A` (M:1789).

## mkfs.fat:--help

- M:1766 prints usage, exit 0; writes nothing.

## mkfs.fat:-V

- The code has no `-V` or `--version`; the banner `mkfs.fat <version> (<date>)` is always printed (M:1505).

## mkfs.fat:--fat-type

- The code has no such option, nor `--label` or `--size`. The long options are `codepage`, `invariant`, `mbr`, `variant`, `offset`, `help` (M:1482-1489).

## structures: what a format writes (non-Atari)

**Boot sector** (`struct msdos_boot_sector`, M:136-174; one 512-byte write at sector 0, M:1387):

| offset | size | field | value |
|---|---|---|---|
| 0 | 3 | jump | `eb XX 90`, XX = `0x3c` (FAT12/16, boot code at 62) or `0x58` (FAT32, code at 90) (M:734-738, template M:187) |
| 3 | 8 | OEM name | `"mkfs.fat"` (M:672) |
| 11 | 2 | BytsPerSec | `sector_size` (M:1139) |
| 13 | 1 | SecPerClus | `bs.cluster_size` after the loop |
| 14 | 2 | RsvdSecCnt | `reserved_sectors` aligned (M:955) |
| 16 | 1 | NumFATs | `nr_fats` (2) |
| 17 | 2 | RootEntCnt | `root_dir_entries` (0 on FAT32) (M:1142) |
| 19 | 2 | TotSec16 | `num_sectors` if `< 65536` else 0 (M:1182-1191) |
| 21 | 1 | Media | `bs.media` |
| 22 | 2 | FATSz16 | FAT length (12/16); 0 on FAT32 |
| 24 | 2 | SecPerTrk | geometry |
| 26 | 2 | NumHeads | geometry |
| 28 | 4 | HiddSec | `hidden_sectors` (0) |
| 32 | 4 | TotSec32 | `num_sectors` if `>= 65536` else 0 |

FAT12/16 tail: 36 drive number, 37 reserved/dirty flags **0** (never set), 38 ext boot signature `0x29` (M:1194), 39 volume ID (4), 43 label (11), 54 type string (8), 62 boot code (448 bytes; message at 62+29 = 91), 510 `55 AA` (M:752).
FAT32 tail: 36 FATSz32, 40 ExtFlags `0` (M:1147), 42 FSVer 0.0, 44 RootClus `2` (M:1150), 48 FSInfo sector (default 1, M:1151-1153; **no option sets it**), 50 BkBootSec, 52 12 zero bytes, 64 drive number, 65 reserved flags 0, 66 `0x29`, 67 volume ID, 71 label, 82 `FAT32   `, 90 boot code (420 bytes), 510 `55 AA`.
Total sectors = `blocks*1024/S + orphaned_sectors`, trimmed to a multiple of `secs_track` unless `-a`; so it may be a few sectors below the file size, and the tail is never used.

**FSInfo** (FAT32 only, M:1318-1342), sector `info_sector` (1), 512 bytes: offset 0 `52 52 61 41`; offset 0x1e0 reserved 4 zero bytes; 0x1e4 `72 72 41 61` (0x61417272); 0x1e8 free count = `cluster_count - 1`; 0x1ec next free = 2; 0x1fe `55 AA`; the rest zero. Copy at `backup_boot + info_sector` (7 by default).

**FAT** (M:1250-1269): entries 0 and 1 set to all ones, then byte 0 = media. FAT12: entry 0 = `0xF00 | media` (bytes `F8 FF FF`, or `F0 FF FF`), entry 1 `0xFFF`. FAT16: entry 0 `0xFF00 | media` (`F8 FF`), entry 1 `0xFFFF` (clean bit set). FAT32: entry 0 `0x0FFFFF00 | media` (`F8 FF FF 0F`), entry 1 `0x0FFFFFFF`, entry 2 (root cluster) `0x0FFFFFF8` (`FAT_EOF`, M:1268; Atari `0x0FFFFFFF`). All else zero (free). All copies identical (the same buffer written `nr_fats` times, zero-padded to `fat_length`, M:1407-1410).

**Root directory**: FAT12/16 region of `RootEntCnt*32` bytes, all zero except the optional label entry; FAT32: cluster 2 (`cluster_size*S` bytes), zero except the optional label entry. No `.`/`..`.

**State**: boot flags byte 0 (not dirty); FAT entry 1 clean bits set.

## base: mkfs.fat -F 12, 1440 KiB

Command shape: `mkfs.fat --invariant -i 1234abcd -F 12 -C <img> 1440`. File length **1 474 560** bytes. `TYPE_FILE != TYPE_FIXED`, so floppy parameters apply (M:559, 586-592): media `0xF0`, 18 spt, 2 heads, 224 root entries, initial cluster size 1. 2880 sectors <= 8192 -> no alignment (M:808-813); 2880 = 160*18, no trimming.
Computation (M:821-850): `fatdata1216 = 2880 - 1 - 14 = 2865`; `clust12` estimate `2*(2865*512+6)/(2*512+6) = 2848`; `fatlength12 = cdiv(((2848+2)*3+1)>>1, 512) = cdiv(4275, 512) = 9`; recount `clust12 = (2865 - 2*9)/1 = 2847`, within `maxclust12 = min(9*2*512/3 = 3072, 4084)`.

| structure | sector | byte offset | size |
|---|---|---|---|
| boot sector | 0 | 0 | 512 (jump `eb 3c 90`, OEM `mkfs.fat`, 512 B/sec, 1 sec/clus, 1 rsvd, 2 FATs, 224 root entries, TotSec16 2880, media F0, FATSz16 9, 18 spt, 2 heads, hidden 0, TotSec32 0, drive 0, `0x29`, ID `cd ab 34 12`, label `NO NAME    `, `FAT12   `, `55 AA`) |
| FAT copy 0 | 1 | 512 | 9 sectors = 4608 |
| FAT copy 1 | 10 | 5120 | 4608 |
| root directory | 19 | 9728 | 14 sectors = 7168 (224 entries; empty unless `-n`) |
| data start (cluster 2) | 33 | 16896 | 2847 clusters x 512 = 1 457 664, to the end of the file |

Cluster count 2847; no unused sectors (33 + 2847 = 2880). No FSInfo, no backup boot sector. FAT entry 0 = `F0 FF FF`.

## base: mkfs.fat -F 16, 64 MiB

Command: `mkfs.fat --invariant -i 1234abcd -F 16 -C <img> 65536`. File length **67 108 864**. 131072 sectors, 8 heads, 32 spt (M:545-548), media F8, drive 0x80, initial cluster size 4, 512 root entries, alignment on (131072 > 8192; a multiple of 32, so no trim).
Computation: `fatdata1216 = 131072 - 4 - 32 = 131036` (reserved aligned 1 -> 4; root 32 sectors); `clust16` estimate `(131036*512+8)/(4*512+4) = 32695`; `fatlength16 = align4(cdiv(32697*2, 512) = 128) = 128`; recount `clust16 = (131036 - 256)/4 = 32695`, within `[4087, min(128*512/2 = 32768, 65524)]`.

| structure | sector | byte offset | size |
|---|---|---|---|
| boot sector | 0 | 0 | 512 (SecPerClus 4, RsvdSecCnt 4, RootEntCnt 512, TotSec16 0, TotSec32 131072, FATSz16 128, 32 spt, 8 heads, media F8, drive 0x80, `FAT16   `) |
| reserved sectors 1-3 | 1 | 512 | zero, 1536 |
| FAT copy 0 | 4 | 2048 | 128 sectors = 65536 |
| FAT copy 1 | 132 | 67584 | 65536 |
| root directory | 260 | 133120 | 32 sectors = 16384 (512 entries) |
| data start (cluster 2) | 292 | 149504 | 32695 clusters x 2048 = 66 959 360 |

292 + 32695*4 = 131072: no unused sectors. FAT entry 0 = `F8 FF`, entry 1 = `FF FF`. No FSInfo/backup.

## base: mkfs.fat -F 32, 256 MiB

Command: `mkfs.fat --invariant -i 1234abcd -F 32 -C <img> 262144`. File length **268 435 456**. 524288 sectors, 16 heads (> 262144), 32 spt (M:545-548), media F8, drive 0x80. FAT32 table: `524288 > 260*1024*2 = 532480` is false -> **1 sector per cluster** (M:623). Reserved 32 (aligned to 1), FSInfo 1, backup 6, 2 FATs.
Computation: `fatdata32 = 524288 - 32 = 524256`; `clust32` estimate `(524256*512+16)/(512+8) = 516190`; `fatlength32 = cdiv(516192*4, 512) = 4033`; recount `clust32 = (524256 - 2*4033)/1 = 516190`; `maxclust32 = 4033*512/4 = 516224` OK; `>= 65525`.

| structure | sector | byte offset | size |
|---|---|---|---|
| boot sector | 0 | 0 | 512 (RootEntCnt 0, TotSec16 0, TotSec32 524288, FATSz16 0, FATSz32 4033, ExtFlags 0, RootClus 2, FSInfo 1, BkBootSec 6, `FAT32   `) |
| FSInfo | 1 | 512 | 512 (free count 516189, next free 2) |
| backup boot sector | 6 | 3072 | 512 (equal to sector 0) |
| backup FSInfo | 7 | 3584 | 512 |
| other reserved | 2-5, 8-31 | | zero |
| FAT copy 0 | 32 | 16384 | 4033 sectors = 2 064 896 |
| FAT copy 1 | 4065 | 2 081 280 | 2 064 896 |
| root directory = cluster 2 | 8098 | 4 146 176 | 1 sector |
| data start (cluster 2) | 8098 | 4 146 176 | 516190 clusters x 512 = 264 289 280 |

8098 + 516190 = 524288: no unused sectors. FAT entries 0 `F8 FF FF 0F`, 1 `FF FF FF 0F`, 2 `F8 FF FF 0F`.

## base: mkfs.fat (no -F), 1440 KiB

Same command without `-F`. `size_fat` stays 0 (size < 512 MiB, M:604); `clust12 = 2847` valid, `clust16 = 0` (below 4087, M:873-877); `size_fat = (0 > 2847) ? 16 : 12` = **FAT12**. Layout identical to `base: mkfs.fat -F 12, 1440 KiB`.

## base: mkfs.fat (no -F), 64 MiB

`size_fat` stays 0; at the first size (4 sectors) `clust12 = 0` (over 4084), `clust16 = 32695` valid -> **FAT16**. Layout identical to `base: mkfs.fat -F 16, 64 MiB`.

## base: mkfs.fat (no -F), 256 MiB

256 MiB < 512 MiB: no auto FAT32. At 4 sectors/cluster `clust12 = 0` and `clust16 > 65524` (-> 0), so the loop doubles to 8: `fatdata1216 = 524288 - 8 - 32 = 524248`; estimate `clust16 = (524248*512+8)/(8*512+4) = 65467`; `fatlength16 = align8(cdiv(65469*2, 512) = 256) = 256`; recount `clust16 = (524248 - 512)/8 = 65467` <= `min(256*512/2 = 65536, 65524)` -> **FAT16, 8 sectors per cluster**.

| structure | sector | byte offset | size |
|---|---|---|---|
| boot sector | 0 | 0 | 512 (SecPerClus 8, RsvdSecCnt 8, RootEntCnt 512, TotSec16 0, TotSec32 524288, FATSz16 256, 32 spt, 16 heads, media F8, drive 0x80, `FAT16   `) |
| FAT copy 0 | 8 | 4096 | 256 sectors = 131072 |
| FAT copy 1 | 264 | 135168 | 131072 |
| root directory | 520 | 266240 | 32 sectors = 16384 |
| data start (cluster 2) | 552 | 282624 | 65467 clusters x 4096 = 268 128 832 |

552 + 65467*8 = 524288. File length 268 435 456. No FSInfo/backup. (An image of 512 MiB or more without `-F` gets FAT32 with the FAT32 cluster table.)

## unobserved

- Exact cluster size of `-F 12` on images far above 4084 clusters, and of the FAT12/16 loop beyond the sizes computed above (the loop at M:821-912 decides).
- Whether the build uses iconv or the internal CP850 table (compile-time): `mkfs.fat:--codepage`.
- `-c` on an image file shorter than the BLOCKS operand.
