# Trace: mkfs.exfat 1.4.5 (and tune.exfat, exfatlabel)

Source `exfatprogs` 1.4.5. Read from code only; no tool was run. Base numbers come from a script that repeats the code's arithmetic (unit folder `tmp/layout.py`); they are `unobserved` until Phase 2 builds the images. All offsets are bytes unless "sec".

## mkfs.exfat: path, order of writes and guards

- Path: `main` parses options, loads the up-case table, opens the target (`exfat_get_blk_dev_info`, `O_RDWR|O_EXCL`), checks for existing signatures, selects the partition type, computes the layout (`exfat_build_mkfs_info`), discards, zeroes, writes a GPT if asked, then `make_exfat`. exfatprogs:mkfs/mkfs.c:1524 main; exfatprogs:lib/libexfat.c:480 exfat_get_blk_dev_info
- Order inside `make_exfat`: main boot region (sectors 0-11), backup boot region (12-23), FAT, allocation bitmap, up-case table, root directory. exfatprogs:mkfs/mkfs.c:1406 make_exfat
- Existing signatures (blkid TYPE or PTTYPE) refuse the format only when stdin and stdout are a tty and `-F` is absent. In a script the target is overwritten without `-F`. exfatprogs:mkfs/mkfs.c:1315 check_existing_filesystem; exfatprogs:lib/libexfat.c:2380 exfat_isatty_stdio (env `EXFAT_TTY_OVERRIDE` overrides)
- Discard happens only on a block device (`-K` turns it off); a file image is never discarded. exfatprogs:mkfs/mkfs.c:1392 exfat_discard_dev
- Zeroing: by default (quick) only the first min(size, 64 KiB) bytes of the target are zeroed; `-f` zeroes all of it. Everything mkfs does not write keeps its old content, including unused FAT entries past 64 KiB, the rest of the bitmap cluster and the rest of the heap. On a new sparse file that content is zero. exfatprogs:mkfs/mkfs.c:1193 exfat_zero_out_disk; exfatprogs:mkfs/mkfs.h:14 EXFAT_HEAD_ZERO_OUT
- The image file length is not changed: mkfs formats the size the target already has (partial last sector ignored). exfatprogs:lib/libexfat.c:480 exfat_get_blk_dev_info
- No minimum volume size is checked outside the GPT path (there 2048 sectors). There is also no check that bitmap, up-case table and root fit in ClusterCount. With the default 1 MiB alignment a target of 2 MiB or less is refused ("boundary alignment is too big"). exfatprogs:mkfs/mkfs.c:1095 exfat_build_mkfs_info; exfatprogs:mkfs/mkfs.c:214 build_gpt

## mkfs.exfat: layout computation and size limits

exfatprogs:mkfs/mkfs.c:1055 exfat_build_mkfs_info (`ss` = sector size, `cs` = cluster size, `ba` = boundary alignment, `start` = the device's partition start offset):

- Refused: `cs < ss`; `ba < ss`.
- `fat_off = round_up(start + 24*ss, ba) - start`.
- `max_clusters = (vol_bytes - fat_off - 8 - 1) / (cs + 4) + 1`; `fat_len = round_up((max_clusters + 2) * 4, ss)`; refused if `fat_len/ss > UINT_MAX` ("too small").
- `heap_off = round_up(start + fat_off + fat_len, ba) - start`; refused if `vol_bytes <= heap_off`.
- `ClusterCount = (vol_bytes - heap_off) / cs` (rounded down; the tail is left outside the heap); refused if `>= 0xFFFFFFF5` ("cluster size is too small"). The spec allows ClusterCount = 2^32-11 itself. exfatprogs:include/libexfat.h EXFAT_MAX_NUM_CLUSTER
- Bitmap at cluster 2, `ceil(ClusterCount/8)` bytes; up-case table in the next cluster; root in the cluster after the up-case table. The root is one cluster.
- Cluster size upper limit 32 MiB (option check). exfatprogs:mkfs/mkfs.c:1586 main; exfatprogs:mkfs/mkfs.h:12 EXFAT_MAX_CLUSTER_SIZE

## mkfs.exfat: defaults

| Value | Default | Pointer |
|---|---|---|
| sector size | the device's (BLKSSZGET); 512 for a file or if the ioctl fails | exfatprogs:lib/libexfat.c:480 exfat_get_blk_dev_info |
| cluster size | by target size in bytes (not by sector size): `< 7 MiB` 512; `<= 256 MiB` 4 KiB; `<= 32 GiB` 32 KiB; else 128 KiB. Exactly 7 MiB gives 4 KiB. With 4096-byte sectors a target under 7 MiB is refused unless `-c` is given | exfatprogs:lib/libexfat.c:306 exfat_set_default_cluster_size |
| boundary alignment | 1 MiB | exfatprogs:include/libexfat.h DEFAULT_BOUNDARY_ALIGNMENT |
| volume serial | `(tv_nsec << 12 \| tv_sec)` of the clock, cut to 32 bits | exfatprogs:mkfs/mkfs.c:37 get_new_serial |
| label | none (label entry present, count 0) | exfatprogs:mkfs/mkfs.c:783 exfat_create_root_dir |
| volume GUID | none (an unused 20h entry reserved) | exfatprogs:mkfs/mkfs.c:797 exfat_create_root_dir |
| up-case table | built-in 5836 bytes, TableChecksum E619D30Dh | exfatprogs:include/upcase_table.h:8 |
| quick / discard | quick on, discard on | exfatprogs:lib/libexfat.c:319 exfat_init_user_input |
| partition table | `auto`: MBR or GPT (>= 2 TiB) only for a whole, non-removable real block device; otherwise none | exfatprogs:lib/libexfat.c:2181 exfat_select_part_type |

## mkfs.exfat:-s

- Accepts 512, 1024, 2048 or 4096 (suffix K); not a power of two, 0, 256 or 8192 and up are refused. exfatprogs:mkfs/mkfs.c:1563 main
- Sets BytesPerSectorShift 9..12, and the unit of every sector field and of the boot regions (region = 12 sectors). exfatprogs:lib/libexfat.c:294 sector_size_bits
- Refused if larger than an explicit `-c`. A mismatch with the device's sector size only warns. exfatprogs:mkfs/mkfs.c:1698 main

## mkfs.exfat:-c

- Power of two, not 0, at most 32 MiB (suffix K or M). exfatprogs:mkfs/mkfs.c:1579 main
- A value below the sector size (e.g. 256) passes parsing and is refused by `exfat_build_mkfs_info`. SectorsPerClusterShift = log2(cs/ss); 32 MiB gives 25 - BytesPerSectorShift. exfatprogs:mkfs/mkfs.c:366 exfat_setup_boot_sector

## mkfs.exfat:-b

- Power of two, not 0, at least the sector size (suffix K or M). The parsed value goes through an `int`, so 4 GiB and up cannot be given. exfatprogs:mkfs/mkfs.c:1593 main
- Aligns both the FAT start (`>= 24` sectors) and the cluster heap start, relative to the device start. A large value gives a large gap before the FAT (FatOffset > 24) and between FAT and heap; `-b` equal to the sector size gives FatOffset 24. exfatprogs:mkfs/mkfs.c:1081 exfat_build_mkfs_info
- GPT needs `ba >= 1 MiB`. exfatprogs:mkfs/mkfs.c:174 build_gpt

## mkfs.exfat:-L

- `-L` / `--volume-label`, and `-n` as an alias. Locale multibyte string converted to UTF-16LE (supplementary characters as surrogate pairs) into 22 bytes: more than 11 code units is an error and nothing is written. Empty string gives count 0. exfatprogs:mkfs/mkfs.c:1548 main; exfatprogs:lib/libexfat.c:1019 exfat_utf16_enc
- mkfs does **not** check for invalid label characters (tune.exfat and exfatlabel do). exfatprogs:mkfs/mkfs.c:783 exfat_create_root_dir

## mkfs.exfat:-U

- An empty argument (or one starting with CR) is ignored. exfatprogs:mkfs/mkfs.c:1559 main
- Format: 32 hex digits, or 36 characters with hyphens at 8, 13, 18, 23; all zero refused. Stored with the first three fields little-endian (bytes 3,2,1,0,5,4,7,6, then 8..15 in order). exfatprogs:lib/libexfat.c:1313 exfat_parse_guid
- The GUID is parsed only while the root directory is written, after boot regions, FAT, bitmap and up-case table. A bad GUID fails the format there and leaves the root cluster zeroed (no label, bitmap or up-case entry). exfatprogs:mkfs/mkfs.c:789 exfat_create_root_dir
- Writes root entry 1 as type A0h (see root entries). exfatprogs:lib/libexfat.c:1412 __exfat_set_volume_guid

## mkfs.exfat:-P

- `-P auto|none|mbr|gpt`. The long form `--partition-table` is declared with no argument: `--partition-table=mbr` is rejected (usage) and `--partition-table mbr` passes a null pointer to `strcmp` (crash expected, `unobserved`). Use `-P`. exfatprogs:mkfs/mkfs.c:886 opts; exfatprogs:mkfs/mkfs.c:1626 main
- On a file or loop device `auto` means none; an explicit `mbr` or `gpt` is honoured. MBR refused at >= 2 TiB; any table refused on a partition. exfatprogs:lib/libexfat.c:2181 exfat_select_part_type
- `mbr`: the volume still starts at sector 0 (PartitionOffset 0 for a file). The boot sector (both copies) gets, inside BootCode: disk signature = volume serial at offset 440, zero at 444, partition entry 1 at 446 (active 80h, type 07h, start LBA 0, length = sector count), entries 2-4 zero; 55AA at 510 is shared. On a 16 MiB / 512-byte target the entry is `80 00 01 00 07 00 81 00 00000000 00800000`. exfatprogs:mkfs/mkfs.c:384 exfat_setup_boot_sector; exfatprogs:lib/libexfat.c:2255 exfat_put_mbr_partition
- `gpt`: protective MBR (type EEh), GPT at LBA 1 and at the end with 128 entries of 128 bytes; one partition from the first 1 MiB boundary (LBA 2048 at 512-byte sectors) to the last aligned sector; needs >= 2048 sectors. The volume is built inside it: PartitionOffset = partition start in sectors, VolumeLength = partition length. exfatprogs:mkfs/mkfs.c:116 build_gpt; exfatprogs:mkfs/mkfs.c:1752 main
- `--disk-guid`, `--part-guid` set GPT GUIDs only; random otherwise. exfatprogs:mkfs/mkfs.c:1654 main
- Without a table, PartitionOffset = the device's partition start / sector size (from sysfs; 0 for a file). exfatprogs:mkfs/mkfs.c:356 exfat_setup_boot_sector; exfatprogs:lib/libexfat.c:480 exfat_get_blk_dev_info

## mkfs.exfat:--volume-serial

- `-i` / `--volume-serial`: `strtoul` base 0 (decimal, 0x hex, leading-0 octal); trailing characters or a value above UINT_MAX refused. Written at boot offset 100, little-endian, in both copies (and as the MBR disk signature). exfatprogs:mkfs/mkfs.c:1641 main; exfatprogs:lib/libexfat.c:2093 DEFINE_PARSE_NUM

## mkfs.exfat:--pack-bitmap

- Moves the bitmap below the aligned heap start into the slack after the FAT: ClusterHeapOffset drops by the bitmap's cluster-rounded length and ClusterCount grows by those clusters; bitmap stays cluster 2, so later cluster numbers are unchanged but every heap byte offset moves. exfatprogs:mkfs/mkfs.c:901 exfat_pack_bitmap
- Silently skipped (the return value is ignored) if the space after the FAT is too small or the cluster limit would be exceeded. The loop repeats when the added clusters make the bitmap need another cluster. exfatprogs:mkfs/mkfs.c:1108 exfat_build_mkfs_info
- After packing the heap start is no longer on the boundary; there is a gap after the FAT unless the slack is used exactly. On the 16 MiB `-c 4096` base: ClusterHeapOffset 4088 sec (byte 2093056), ClusterCount 3585, bitmap 449 bytes, root still cluster 5 at byte 2105344.

## mkfs.exfat:--upcase

- Replaces the built-in table with the file's bytes, unchecked except size: more than 131072 bytes refused. TableChecksum is computed over the file bytes, DataLength = file length, rest of the cluster(s) zeroed. exfatprogs:mkfs/mkfs.c:940 exfat_load_upcase; exfatprogs:mkfs/upcase.c exfat_create_upcase_table
- Empty file: no up-case table entry (root entry 3 stays zero, so it ends the directory), yet the FAT still gets an EOF entry for the zero-length table's "cluster" and one more for the root one cluster later, and the bitmap marks that extra cluster used (root = cluster after the bitmap). exfatprogs:mkfs/mkfs.c:609 write_fat_entries; exfatprogs:mkfs/mkfs.c:806 exfat_create_root_dir (outcome `unobserved`)

## mkfs.exfat: other options

- `-f` full zeroing; `-F` overwrite on a tty; `-C` read back what was written; `-K` no discard; `-q`, `-v`; `-V` prints the version and exits with failure. None changes the structures. exfatprogs:mkfs/mkfs.c:1614 main
- `--bootcode-msg`: replaces the BootCode message, cut at 290 bytes, CRLF appended if missing and room allows. exfatprogs:lib/libexfat.c:2350 exfat_put_bootstrap_code; exfatprogs:include/libexfat.h:122

## sectors 0 and 12 (boot sector)

Both are built by the same function, so they are identical. exfatprogs:mkfs/mkfs.c:335 exfat_setup_boot_sector; exfatprogs:mkfs/mkfs.c:410 exfat_write_boot_sector

| offset | len | value |
|---|---|---|
| 0 | 3 | EB 76 90 |
| 3 | 8 | `EXFAT   ` |
| 11 | 53 | zero |
| 64 | 8 | PartitionOffset |
| 72 | 8 | VolumeLength (sectors) |
| 80 | 4 | FatOffset |
| 84 | 4 | FatLength |
| 88 | 4 | ClusterHeapOffset |
| 92 | 4 | ClusterCount |
| 96 | 4 | FirstClusterOfRootDirectory |
| 100 | 4 | VolumeSerialNumber |
| 104 | 2 | FileSystemRevision, bytes 00 01 (1.00) |
| 106 | 2 | VolumeFlags 0 |
| 108 | 1 | BytesPerSectorShift |
| 109 | 1 | SectorsPerClusterShift |
| 110 | 1 | NumberOfFats 1 |
| 111 | 1 | DriveSelect 80h |
| 112 | 1 | PercentInUse FFh (not available; never updated by mkfs) |
| 113 | 7 | zero |
| 120 | 390 | BootCode: 29 bytes of x86 code (`0E 1F BE 95 7C ...`, message pointer 7C95h), then "This exFAT/GPT volume is not bootable.\r\nPlease insert a bootable disk and press any key to try again.\r\n" (ends at offset 251), rest zero; MBR fields at 440..509 with `-P mbr` |
| 510 | 2 | 55 AA |

With sectors above 512 bytes, bytes 512 to the end are zero. exfatprogs:lib/libexfat.c:2350 exfat_put_bootstrap_code

## sectors 1-8 and 13-20 (extended boot sectors)

Each: zero except the last two bytes of the sector, 55 AA; the last four bytes read AA550000h (ExtendedBootSignature). exfatprogs:mkfs/mkfs.c:457 exfat_write_extended_boot_sectors

## sectors 9, 10 and 21, 22 (OEM parameters, reserved)

All zero (no OEM parameters are ever written). exfatprogs:mkfs/mkfs.c:506 exfat_write_oem_sector

## sectors 11 and 23 (boot checksum)

The 32-bit checksum of sectors 0-10 (bytes 106, 107, 112 of sector 0 skipped) repeated to fill the sector, little-endian. Rotate-right-and-add over every byte. Both regions hold the same value. exfatprogs:lib/libexfat.c:268 boot_calc_checksum; exfatprogs:lib/libexfat.c:1698 exfat_write_checksum_sector

## FAT entries 0 and 1 and the system chains

- One FAT only. Entry 0 = FFFFFFF8h, entry 1 = FFFFFFFFh. exfatprogs:mkfs/mkfs.c:648 exfat_create_fat_table
- The bitmap, up-case table and root each get a contiguous FAT chain (n -> n+1, last FFFFFFFFh); NoFatChain does not apply to these entries. All other entries are left as they were (zero after zeroing). exfatprogs:mkfs/mkfs.c:609 write_fat_entries
- Used clusters = bitmap + up-case + root clusters; bits 0..used-1 set (cluster 2 = bit 0), written as `ceil(ClusterCount/8)` bytes at the bitmap start; the rest of the bitmap cluster is not written by this step. exfatprogs:mkfs/mkfs.c:702 exfat_create_bitmap

## root entries

The whole root cluster is zeroed, then four 32-byte entries are written. All fields not listed are zero. exfatprogs:mkfs/mkfs.c:758 exfat_create_root_dir; exfatprogs:include/exfat_ondisk.h struct exfat_dentry

| index | type | content |
|---|---|---|
| 0 | 83h Volume Label | CharacterCount at 1, UTF-16LE label at 2..23 (count 0 and zeros without `-L`) |
| 1 | 20h (unused A0h) or A0h Volume GUID | 20h: all else zero. A0h (`-U`): SecondaryCount 0 at 1, SetChecksum at 2 (over the 32 bytes without 2-3), flags 0 at 4, GUID at 6..21 |
| 2 | 81h Allocation Bitmap | BitmapFlags 0 at 1, FirstCluster 2 at 20, DataLength (bitmap bytes) at 24 |
| 3 | 82h Up-case Table | TableChecksum at 4, FirstCluster at 20, DataLength (table bytes) at 24; absent if the up-case file is empty |
| 4.. | 00h | end of directory |

## base: mkfs.exfat -c 4096 on 16 MiB

File 16,777,216 bytes, regular file, no `-i` (serial random). Computed, `unobserved` until built. exfatprogs:mkfs/mkfs.c:1055 exfat_build_mkfs_info

- BytesPerSectorShift 9, SectorsPerClusterShift 3, PartitionOffset 0, VolumeLength 32768 sec.
- Main boot region 0..6143; backup 6144..12287; zero gap to 1048575.
- FAT: FatOffset 2048 sec (byte 1048576), FatLength 30 sec (15360 bytes). Entries: [0] FFFFFFF8, [1] FFFFFFFF, [2] FFFFFFFF, [3] 4, [4] FFFFFFFF, [5] FFFFFFFF; rest 0.
- ClusterHeapOffset 4096 sec (byte 2097152), ClusterCount 3584, heap ends at 16777216 (no tail). FirstClusterOfRootDirectory 5. Cluster N is at 2097152 + (N-2)*4096.
- Bitmap: cluster 2 (byte 2097152), 448 bytes, first byte 0Fh.
- Up-case: clusters 3-4 (byte 2101248), 5836 bytes, TableChecksum E619D30Dh.
- Root: cluster 5 (byte 2109440), 4096 bytes: label 83h at +0, 20h at +32, bitmap entry at +64 (DataLength 448), up-case entry at +96 (cluster 3, length 5836).
- Boot checksum depends on the serial; with `-i 0x12345678` it is 24D66223h (sectors 11 and 23).

## base: mkfs.exfat default on 64 MiB

File 67,108,864 bytes. Cluster size 4 KiB by default, sector 512. Computed, `unobserved` until built. exfatprogs:lib/libexfat.c:306 exfat_set_default_cluster_size

- Shifts 9 / 3, PartitionOffset 0, VolumeLength 131072 sec.
- FAT: offset 2048 sec (byte 1048576), length 126 sec (64512 bytes). Entries as in the 16 MiB base: [0] FFFFFFF8, [1] FFFFFFFF, [2] FFFFFFFF, [3] 4, [4] FFFFFFFF, [5] FFFFFFFF.
- Heap: 4096 sec (byte 2097152), ClusterCount 15872, no tail. Root cluster 5.
- Bitmap: cluster 2 (byte 2097152), 1984 bytes, first byte 0Fh.
- Up-case: clusters 3-4 (byte 2101248), 5836 bytes, E619D30Dh.
- Root: cluster 5 (byte 2109440); entries as above, bitmap DataLength 1984.
- With `-i 0x12345678` the boot checksum is 84C6E283h.

## base: mkfs.exfat -s 4096 on 64 MiB

File 67,108,864 bytes, sector 4096, default cluster 4 KiB (one sector). Computed, `unobserved` until built. exfatprogs:mkfs/mkfs.c:1563 main

- BytesPerSectorShift 12, SectorsPerClusterShift 0, PartitionOffset 0, VolumeLength 16384 sec.
- Main boot region 0..49151; backup 49152..98303 (sectors 12-23 at 4096 bytes).
- FAT: offset 256 sec (byte 1048576), length 16 sec (65536 bytes); entries as above.
- Heap: 512 sec (byte 2097152), ClusterCount 15872. Root cluster 5.
- Bitmap: cluster 2 (byte 2097152), 1984 bytes. Up-case: clusters 3-4 (byte 2101248), 5836 bytes. Root: cluster 5 (byte 2109440).
- Extended boot sectors end in 55 AA at sector offset 4094; checksum sector holds 1024 copies. With `-i 0x12345678` the checksum is 55EDA281h.
- The first 64 KiB zeroing does not reach the whole backup region but every backup sector is written.

## tune.exfat: options and common guards

- `-l` print label, `-L` set, `-u` print GUID, `-U` set, `-i` print serial, `-I` set serial. Exactly one device argument; with several actions the last wins. exfatprogs:tune/tune.c:48 main
- The device is opened `O_RDWR|O_EXCL` even for printing. exfatprogs:lib/libexfat.c:480 exfat_get_blk_dev_info
- Label and GUID operations first read the boot sector: name `EXFAT   `, ClusterCount <= 0xFFFFFFF5, sector shift 9..12, cluster shift <= 25 - sector shift, cluster <= 32 MiB; then the root FAT chain must be valid (no loop, in-heap). Boot checksum, VolumeFlags and the backup region are not looked at. exfatprogs:lib/libexfat.c:2032 read_boot_sect; exfatprogs:lib/libexfat.c:1141 valid_boot_size_bits; exfatprogs:lib/libexfat.c:2000 exfat_root_clus_count
- None of the writes sets VolumeDirty, updates PercentInUse or calls fsync. exfatprogs:tune/tune.c:48 main

## tune.exfat:-L

- Argument is copied into a buffer of 11*MB_LEN_MAX+1 bytes (longer is cut there) then converted; more than 11 UTF-16 units is an error. exfatprogs:tune/tune.c:88 main; exfatprogs:lib/libexfat.c:1255 exfat_set_volume_label
- Refused characters: below 0020h and `" * / : < > ? \ |`. The error message prints a byte of the multibyte input, not the bad UTF-16 unit. exfatprogs:include/libexfat.h:236 exfat_bad_char
- Writes: the first root entry of type 83h is rewritten (label field zeroed, CharacterCount and name set; other bytes kept). With none in use, a new 83h entry goes into the first free slot (any type below 80h, including mkfs's 20h GUID placeholder), extending the root by a cluster if there is no room. Empty string gives an in-use 83h entry with count 0; the entry is never deleted. No checksum. exfatprogs:lib/libexfat.c:1255 exfat_set_volume_label; exfatprogs:lib/exfat_dir.c:423 exfat_lookup_dentry_set; exfatprogs:lib/exfat_dir.c:1020 exfat_add_dentry_set
- `-l`: fails if no 83h entry; prints nothing and succeeds for count 0; count > 11 is an error. exfatprogs:lib/libexfat.c:1215 exfat_read_volume_label

## tune.exfat:-U

- Non-empty: the existing A0h entry, or the first free slot, is cleared and written as A0h with SetChecksum and the GUID (format rules as mkfs `-U`). exfatprogs:lib/libexfat.c:1436 exfat_set_volume_guid; exfatprogs:lib/libexfat.c:1412 __exfat_set_volume_guid
- Empty string (or leading CR): deletes: the A0h entry becomes 20h, other bytes (GUID and checksum) stay. No entry: success, nothing written. exfatprogs:lib/libexfat.c:1469 exfat_set_volume_guid
- A bad GUID string writes nothing. `-u`: fails if no in-use A0h entry; a wrong checksum prints "GUID is corrupted ..." and succeeds. exfatprogs:lib/libexfat.c:1384 exfat_read_volume_guid

## tune.exfat:-I

- `strtoul` base 0; above UINT_MAX or trailing text refused. `-i` prints `volume serial : 0x%x`. exfatprogs:tune/tune.c:104 main; exfatprogs:lib/libexfat.c:1742 exfat_show_volume_serial
- Guards: name `EXFAT   ` and shift bits only (no checksum, no root check). exfatprogs:lib/libexfat.c:1814 exfat_set_volume_serial
- Writes: the **main** boot sector with the new serial to sector 0, the same buffer to sector 12 (so the backup boot sector becomes a copy of the main one, VolumeFlags and PercentInUse included), then recomputes both checksum sectors from disk (sectors 0-10 and 12-22). A stale or wrong checksum, or a damaged extended/OEM sector, is thereby re-signed. "New volume serial" is printed even after a failure. exfatprogs:lib/libexfat.c:1814 exfat_set_volume_serial; exfatprogs:lib/libexfat.c:1773 exfat_update_boot_checksum
- With `-P mbr` volumes the MBR disk signature is not updated. exfatprogs:lib/libexfat.c:1814 exfat_set_volume_serial

## exfatlabel

- `exfatlabel dev` reads the label, `exfatlabel dev label` sets it, `exfatlabel -i dev` / `exfatlabel -i dev serial` read and set the serial; `-i` must come before the device. exfatprogs:label/label.c:36 main
- Set and read use the same library functions as `tune.exfat -L`/`-l`/`-I`, with the same guards and writes (the label argument is not truncated first). exfatprogs:label/label.c:36 main
