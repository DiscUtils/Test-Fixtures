# Trace: linux-fat-reader-dir and fsck-fat-dir

Sources: linux v7.3 `fs/fat/{dir.c,namei_vfat.c,namei_msdos.c,inode.c,misc.c,cache.c,fatent.c,fat.h}`, `fs/nls/`,
`include/uapi/linux/msdos_fs.h`; dosfstools v4.2 `src/{check.c,lfn.c,file.c,boot.c,common.c,fsck.fat.c,charconv.c}`.
Pointer form: `linux:<path>:<line> <symbol>` (paths under `fs/fat/` unless given) / `dosfstools:src/<file>:<line> <symbol>`.

Constants: `IS_FREE(n)` = first byte 0x00 or 0xE5 (include/uapi/linux/msdos_fs.h:53). `ATTR_EXT` = 0x0F (msdos_fs.h:47).
`ATTR_UNUSED` = 0x2E (msdos_fs.h:45). `CASE_LOWER_BASE` 8, `CASE_LOWER_EXT` 16 (msdos_fs.h:49-50).
Reader defaults (vfat mount): `errors=remount-ro`, `shortname=winnt` (display winnt, create win95, the `mixed` mode), `check=n`, `numtail=1`, `nocase=0`, `dotsOK=0`,
`utf8=0`, `codepage` 437, `iocharset` iso8859-1 (inode.c:1953-1977 `fat_init_fs_context`; Kconfig:80-109 FAT_DEFAULT_CODEPAGE, FAT_DEFAULT_IOCHARSET, FAT_DEFAULT_UTF8 n). msdos mount: `shortname` 0, `rodir` 1.

Reader paths. Listing: `fat_readdir` (dir.c:741) -> `__fat_readdir` (dir.c:592) -> `fat_get_entry_eod` (dir.c:143) -> `fat__get_entry` (dir.c:84) -> `fat_bmap` (cache.c:353).
Lookup: `vfat_lookup` (namei_vfat.c:698) -> `vfat_find` (:689) -> `fat_search_long` (dir.c:502) -> `fat_build_inode` (inode.c:594) -> `fat_fill_inode` (inode.c:513).
In a read-only mount `fat_fs_error` (misc.c:21-41) prints the error and changes nothing more (already ro); `errors=panic` panics.

fsck paths: `scan_root` (check.c:1032) -> `add_file` (:901) per entry -> `check_dir` (:656) -> `check_files`/`check_file` (:646/:450) -> `subdirs` (:1013) -> `scan_dir` (:956).
fsck modes: `-a` sets rw=1, interactive=0 (fsck.fat.c:136-137); `-n` and `-v`-style read-only modes set rw=0, interactive=0 (fsck.fat.c:141-142, 173-174; which line is which option is `unobserved`, found by grep only). `get_choice(N, msg, ...)` prints `msg` and returns N when not interactive (common.c:157-172). So the first argument of each `get_choice` below is the `-a` decision. Whether `-n` suppresses writes is `unobserved` (io.c not read).

# Part 1: the reader (linux)

## check: end-of-directory marker and entries after it
- `fat_get_entry_eod` (dir.c:143-157): when the fetched entry has `name[0] == 0` it releases the buffer, sets `*pos = dir->i_size` and returns -1. Everything after the first 0x00 entry is never read by readdir (dir.c:629), `fat_parse_long` (dir.c:355), lookup (dir.c:517), `fat_get_short_entry` (dir.c:913; so `fat_subdirs` dir.c:979, `fat_dir_empty` dir.c:954, `fat_scan` dir.c:998, the `..` search dir.c:936).
- Entries after the 0x00 are invisible and not counted as subdirectories.
- A 0x00 reached while an LFN is being collected: `PARSE_EOF` (dir.c:355-356), listing ends; the half-collected name and the entry are not shown (dir.c:660-661; lookup dir.c:537-538).
- A directory with no 0x00 ends at the end of its chain. FAT12/16 root: `fat_bmap` returns phys 0 past `dir_entries >> dir_per_block_bits` sectors (cache.c:361-367). No error.

## check: deleted entries (0xE5) and the 0x05 lead byte
- vfat readdir: `name[0] == 0xE5` -> `record_end`, skipped (dir.c:638-639); short-only/msdos: `IS_FREE` skipped (dir.c:645). Lookup: skipped (dir.c:521-526). `fat_get_short_entry` skips `IS_FREE` (dir.c:915).
- 0x05 lead byte: `fat_parse_short` maps `work[0] == 0x05` to 0xE5 before code-page conversion (dir.c:409-414); the name is listed with the code-page character for 0xE5 (cp437: U+03C3, converted through `iocharset`, `?` when unmappable). A live entry with first byte 0x05 is read as live.
- msdos lookup stores 0x05 for a typed 0xE5 (namei_msdos.c:59-68).

## check: . and .. (missing, wrong cluster, wrong place)
- readdir: an entry whose 11 name bytes equal `MSDOS_DOT` or `MSDOS_DOTDOT` is emitted with `dir_emit_dot` / `dir_emit_dotdot` (dir.c:701-706), wherever it is and whatever its cluster or attribute. The cluster fields of `.` and `..` are never read by readdir.
- Root directory: the dots are faked by the VFS (`dir_emit_dots`, dir.c:614-621); on-disk dot entries in the root are emitted as dots again.
- Missing dots: no name check, but `fat_fill_inode` (inode.c:525-541) sets `nlink = fat_subdirs(inode)`, which counts every non-free, non-volume entry with `ATTR_DIR` before the 0x00 (dir.c:970-985; `.` and `..` included), then `fat_validate_dir` (inode.c:494-510) returns `-EIO` ("corrupted directory (invalid entries)", `fat_fs_error`) when the count is below 2. A subdirectory with fewer than two directory-attribute entries cannot be entered (lookup of it fails with EIO); the parent still lists it.
- Wrong cluster in `.` / `..`: no effect. Dots out of place: still emitted as dots and counted for nlink.
- msdos name handling of dots in lookup (`dotsOK`, namei_msdos.c:35-42) and the VFS side of `.`/`..`: `unobserved`.

## check: short-name bad characters, lower case, spaces
- No validation in readdir: `fat_parse_short` (dir.c:388-497) converts bytes through `nls_disk`; control characters and `*?<>|":\` in a stored name are listed as is.
- An embedded 0x00 inside the base or extension ends that part (dir.c:418-419, 454-455); the rest of the part is dropped.
- Trailing spaces trimmed (only a non-space sets `name_len`, dir.c:428-431, 465-468); interior spaces kept. A name of all spaces gives `name_len == 0` and the entry is not listed (readdir dir.c:689-691; lookup dir.c:546-548). Blank base with an extension lists as `.EXT` form (dir.c:445-450).
- Lower-case bytes stored in a short name are listed as stored on vfat (no upper-casing on read, modes below); msdos lower-cases ASCII unless `nocase` (dir.c:426, 463).
- Lookup, vfat: no character filter, the converted short name and the long name are compared (dir.c:546-562). Lookup, msdos: `msdos_format_name` (namei_msdos.c:19-119) gives `-EINVAL` for `*?<>|"` (unless `check=r`), bytes < 0x20, `:`, `\`, a trailing space, and (strict) upper case and `+=,; `; `msdos_find` then returns `-ENOENT` (namei_msdos.c:129-131): such entries are listed but cannot be opened by name on `-t msdos`.

## check: case bits and shortname= modes
- Only bits 0x08 and 0x10 of the byte at 0x0C are read (dir.c:423, 459); other bits ignored. No check that the bits agree with the stored case.
- `fat_shortname2uni` (dir.c:261-279), vfat only: `shortname=lower` lowers every part through `charset2lower`; `win95` converts as stored, case bits ignored; `winnt` and `mixed` (display winnt, the default) lower a part when its case bit is set. Values: inode.c:1171-1176. Bare `nocase` on vfat sets `shortname=win95` (inode.c:1222-1230).
- `fat_short2lower_uni` (dir.c:233-258) lowers only single-byte results; a DBCS pair is kept.
- msdos mount: case bits ignored.

## check: names that collide
- readdir lists every live entry; two entries with the same short or long name are both listed (no collision test).
- Lookup returns the first entry in directory order whose short name or long name matches (dir.c:551-562, `fat_name_match` dir.c:281-291): case-insensitive with `check=n`/`r` (`nls_strnicmp` on `nls_io`), exact with `check=s`. The dentry layer is also case-insensitive (`vfat_ci_dentry_ops`: `vfat_hashi`, `vfat_cmpi`, namei_vfat.c:132-167; `setup` :1192-1199), and trailing dots of the looked-up name are ignored (`vfat_striptail_len`, :102-112).
- The short name of an entry is compared before its long name; first match in order wins.

## check: LFN slots, ordinal sequence and last-slot bit
- vfat only (`isvfat && attr == ATTR_EXT`, dir.c:649). On an msdos mount the slots are skipped by the `ATTR_VOLUME` test (dir.c:645).
- `fat_parse_long` (dir.c:318-377): the first slot must have bit 0x40, else `PARSE_INVALID` (dir.c:335-336), and that slot alone is skipped. `slots = id & ~0x40`; `slots == 0` or `> 20` -> `PARSE_INVALID` (dir.c:337-339). Bits 0x20 and 0x80 are not masked: an id with 0x20 set gives `slots >= 32`, invalid.
- Next slots: the next entry is fetched (dir.c:355); if its `attr != ATTR_EXT` -> `PARSE_NOT_LONGNAME` (dir.c:360-361): the entry is processed again as an ordinary entry (`goto parse_record`), the collected name dropped. If `(id & ~0x40) != expected` or the checksum differs from the first slot's: `goto parse_long` (dir.c:362-365), a restart with this slot as a new first slot (needs 0x40 else `PARSE_INVALID`). The required order is N|0x40, N-1, ..., 1. A 0x40 bit on a later slot is masked for the sequence test but terminates the string at that slot (`unicode[offset+13] = 0` for any slot with the bit, dir.c:353-354).
- After slot 1 (`slot == 0`, dir.c:357) the next entry is the short entry: `name[0] == 0xE5` -> `PARSE_INVALID` (dir.c:367-368; that short entry is consumed, the file is not listed); `attr == ATTR_EXT` -> `goto parse_long` (dir.c:369-370); free or `ATTR_VOLUME` -> `PARSE_INVALID` (dir.c:371-372). End of directory in the middle -> `PARSE_EOF`.
- Slot attribute test is equality with 0x0F (dir.c:360, 649). An entry with 0x0F plus other bits (0x2F, 0x4F, 0x8F) is not a slot; it has `ATTR_VOLUME` so it is skipped (dir.c:640).
- Content: 13 UCS-2 characters per slot (`fat16_towchar` on `name0_4`, `name5_10`, `name11_12`, dir.c:349-351).

## check: LFN checksum mismatch
- `fat_checksum(de->name)` (fat.h:241-250) differs from the first slot's checksum: `*nr_slots = 0` (dir.c:373-374), so the long name is dropped and the short name is listed (readdir dir.c:663 then 689; lookup dir.c:554). No message, no error. Only the first slot's checksum is compared against the short entry; a different checksum in another slot restarts the parse at that slot (dir.c:364-365).

## check: orphan slots, slots without a short entry, deleted slots
- Broken sequences: slots are skipped one at a time (`PARSE_INVALID`) or the parse restarts (above); never an error, never listed.
- A deleted slot (first byte 0xE5, attr 0x0F) at top level: skipped (dir.c:638-639; lookup dir.c:521-522). Inside a sequence: `0xE5 & ~0x40 = 0xA5` differs from the slot number, `goto parse_long`, then `slots = 0xA5 > 20` -> `PARSE_INVALID` (dir.c:337-339).
- A deleted short entry after a complete slot set: dropped (dir.c:367-368). A slot set followed by a 0x00 entry: `PARSE_EOF`.

## check: LFN first-cluster field, reserved byte, type byte
- Not read. `fat_parse_long` uses `id`, `attr`, `alias_checksum` and the three name parts only (dir.c:333-364). The fields at slot offsets 0x0C and 0x1A have no effect and no warning.

## check: LFN padding, terminator, names longer than 255, unpaired surrogates
- A terminator is forced after the last-ordinal slot (`unicode[offset+13] = 0`, dir.c:353-354); the buffer holds `20*13+1` characters (dir.c:33-34). `uni16_to_x8` stops at the first 0x0000 (`while (*ip ...)`, dir.c:180): anything after it (0xFFFF padding, garbage) is ignored. 0xFFFF padding without a 0x0000 inside the last slot is converted (non-utf8: unmappable -> `?`, or `:xxxx` with `uni_xlate`, dir.c:187-198).
- Names over 255 characters (up to 20 slots = 260): accepted (dir.c:338); the converted buffer is `PATH_MAX - FAT_MAX_UNI_SIZE` (dir.c:665); overflow gives the warning "filename was truncated while converting." and a truncated name (dir.c:205-208). Whether the VFS refuses an over-NAME_MAX name in `dir_emit`: `unobserved`. 21 or more slots -> `PARSE_INVALID` (dir.c:338).
- Unpaired surrogates: with `utf8=0` the character goes through `nls_io->uni2char`; a surrogate has no table entry, so `?` (or `:xxxx` with `uni_xlate`) (dir.c:187-198); the iso8859-1 table itself was not read (`unobserved`). With `utf8=1`, `utf16s_to_utf8s(..., UTF16_HOST_ENDIAN)` (dir.c:155-157): its surrogate handling is in `lib/`, outside the pinned paths: `unobserved`.
- Lookup compares the converted long name (dir.c:554-562).

## check: attribute combinations (directory and volume bits, volume label in a subdirectory, reserved bits 0x40 and 0x80)
- Any non-slot entry with `ATTR_VOLUME` (0x08) set, whatever else is set (0x18, 0x28, a 0x08 label in a subdirectory): skipped by readdir (dir.c:640, 645), lookup (dir.c:523-524), `fat_get_short_entry` (dir.c:915), so not counted by `fat_subdirs`. A label entry in a subdirectory is invisible like the root one; no message.
- `ATTR_DIR` without `ATTR_VOLUME` and a non-free name: directory inode (inode.c:525), `DT_DIR` in readdir (dir.c:717).
- Reserved bits 0x40 and 0x80: no check. `fat_save_attrs` keeps `attrs & ATTR_UNUSED` (plus RO when the mode cannot hold it, fat.h:233-239); `fat_make_mode` uses RO and DIR only (fat.h:210-220). The entry is listed normally. Combined with 0x0F (0x4F, 0x8F) it is not a slot and is skipped through `ATTR_VOLUME`.
- Hidden and system have no effect on listing (`sys_immutable` only sets immutable, inode.c:557-560); an msdos mount with `dotsOK=yes` prefixes '.' to hidden names (dir.c:404-407). Read-only on a directory: `rodir` (fat.h:213; vfat default 0, msdos default 1, inode.c:1960-1965).

## check: directory size, chain, zero first cluster, FAT12/16 root count, FAT32 root chain
- Subdirectory size is taken from the FAT chain; the size field of the entry is ignored (`fat_calc_dir_size`, inode.c:477-492: `i_size = (fclus+1) << cluster_bits`; `i_start == 0` gives size 0 without error).
- `fat_get_cluster` (cache.c:220-284): a start cluster outside `[2, max_cluster)` -> `-EIO` (cache.c:233-238); a free (0) FAT value in the chain -> `-EIO` "invalid cluster chain" (cache.c:264-269); a value at or above the bad-cluster value reads as EOF (fatent.c:133-153 `ent_get`); a value outside the valid range -> `-EIO` (`fat_ent_read` fatent.c:361-365); a loop -> `-EIO` after `s_maxbytes >> cluster_bits` links (cache.c:253-259).
- An error in `fat_calc_dir_size` fails `fat_fill_inode` (inode.c:533-535): lookup/stat/chdir of that directory returns EIO; the parent listing still shows it.
- Zero first cluster of a non-root directory (or one equal to the FAT32 root cluster): size 0, then `fat_validate_dir` -> `-EIO` "corrupted directory (invalid i_start)" (inode.c:503-507).
- FAT12/16 root: size `dir_entries * 32`, start 0 (`fat_read_root` inode.c:1368-1371). The mount is refused ("bogus number of directory entries") when `dir_entries & (dir_per_block - 1)` is nonzero (inode.c:1756-1762); `dir_per_block = blocksize / 32` (inode.c:1752), 16 for 512-byte sectors, so `BPB_RootEntCnt` must be a multiple of `bytes per sector / 32`.
- FAT32 root: `i_start = root_cluster`, size from the chain (inode.c:1363-1367). An error there makes `fat_read_root` fail and the mount fails (inode.c:1862-1864). Whether `fat_fill_super` refuses a FAT32 root cluster of 0 or out of range earlier (inode.c:1693-1712 not read in full): `unobserved`. A zero `i_start` for the FAT32 root would give an empty root of size 0 (inode.c:483-484).
- Root nlink: `fat_subdirs + 2` (inode.c:1380).

## check: file size against chain length (as read from a directory entry)
- Size = the entry's 32-bit size (inode.c:551); start = `fat_get_start` (fat.h:291-298; high word used on FAT32 only).
- Reading maps blocks through `is_exceed_eof` (cache.c:328-351): blocks at or beyond `i_size` are not mapped, so clusters in excess of the size are never read. Chain shorter than the size: `fat_bmap_cluster` finds EOF at the missing cluster -> `fat_fs_error("request beyond EOF")` and `-EIO` (cache.c:286-303); earlier blocks read normally, the read fails at the first block past the chain.
- Size above 0 with start 0: `fat_bmap_cluster` returns 0 (cache.c:291-292) so the block is unmapped (inode.c:132-139); the resulting read (zeros) is in `fs/mpage.c`, outside the pinned paths: `unobserved`.
- Size 0 with a chain: size 0 reported, nothing read. Start cluster out of range: `-EIO` at the first access (cache.c:233-238); listing is unaffected.

## check: times and dates out of range
- `fat_time_fat2unix` (misc.c:209-242) never validates and returns no error: `month = max(1, (date >> 5) & 0xf)` (month 0 -> 1; months 13-15 index `days_in_year[13..15] = 0`, misc.c:196-199, i.e. a January offset, plus the leap-day add for `month > 2` in a leap year, misc.c:223); `day = max(1, date & 0x1f) - 1` (day 0 -> 1; day 31 of a short month rolls into the next month); seconds `(time & 0x1f) << 1` (30-31 give 60 and 62 s, added unclamped); minutes up to 63 and hours up to 31 added unclamped (misc.c:226-228). Date 0 is 1980-01-01. 2100 is not leap (misc.c:191-193, 221-224).
- Fields used (inode.c:566-577): mtime and ctime from `time`/`date` (tenths 0). vfat: atime from `adate` (time 0), creation time from `ctime`, `cdate`, `ctime_cs`. msdos: atime is mtime truncated to the day.
- Tenths byte: `time_cs / 100` seconds and `(time_cs % 100) * 10` ms, unclamped (200-255 add 2 s plus up to 550 ms); only the creation time uses it (inode.c:574-575). No error, no message.
- Zone: `tz=`, `time_offset=` or the system zone (`fat_tz_offset`, misc.c:201-206).

## check: code page handling of short-name bytes 0x80-0xFF and DBCS lead bytes
- `nls_disk = load_nls("cp<codepage>")` (inode.c:1827-1832); not found -> "codepage ... not found", mount refused. A failed `iocharset` load (utf8=0) also refuses (inode.c:1836-1838).
- vfat short names: `fat_shortname2uni` -> `char2uni` (dir.c:220-231). Byte >= 0x80 maps through the code page (cp437: `nls_cp437.c:358-364`; a table entry of 0x0000 gives `-EINVAL`, shown as `?`, 1 byte). Then converted to `iocharset` (default iso8859-1; characters outside it become `?`, or `:xxxx` with `uni_xlate`, dir.c:187-198) or UTF-8 with `utf8`.
- DBCS (cp932, `nls_cp932.c:7877-7905`): lead plus trail byte is one character (`chl == 2`); in vfat `i += min(chl, 8 - i)` (dir.c:435, 472), so a pair crossing the 8th or 11th byte is cut. An invalid pair gives `?` and 1 byte. Whether the DBCS tables are built: `unobserved`.
- msdos: bytes pass through unconverted (`ptname[i] = work[i]` for multi-byte, dir.c:437-439); single ASCII bytes are lowered with `fat_tolower` unless `nocase` (dir.c:426).
- Lookup compares converted names case-insensitively through `nls_io`.

## check: msdos personality listing
- `isvfat == 0`: `__fat_readdir` uses `if ((attr & ATTR_VOLUME) || IS_FREE(name)) goto record_end` (dir.c:644-647); no slot parsing; names from `fat_parse_short` (non-vfat paths, dir.c:426, 449, 463). Mount options change only the form of the name (`nocase`, `dotsOK`, `codepage`).

# Part 2: fsck.fat (dosfstools v4.2)

Scan: FAT12/16 root: `root_entries` entries from `root_start` (check.c:1043-1046). FAT32 root: one synthetic entry (`add_file` offset 0 builds a `DIR_ENT` with `ATTR_DIR` and `root_cluster`, check.c:908-917; `scan_root` check.c:1040-1041). Each entry goes to `add_file`, then `check_dir`, `check_files`, then subdirectories recursively (`subdirs` check.c:1013-1022).

## fsck: end-of-directory marker and entries after it
- No end-marker logic. `add_file` treats 0x00 and 0xE5 the same: `lfn_check_orphaned(); return` (check.c:924-927). Scanning goes on to the end of the root region or the chain (check.c:987-994, 1043). Live entries after a 0x00 are parsed and checked as live (names, chains, duplicates); nothing is reported for the marker itself and nothing is changed. The Linux reader ignores those entries; fsck does not.

## fsck: deleted entries (0xE5) and the 0x05 lead byte
- 0xE5 entries are skipped (check.c:456-457, 924-927). A pending LFN is ended as orphaned there (see LFN section).
- 0x05 lead: `bad_name` exempts it from the `< 0x20` test (check.c:167); `file_name` shows it as 0xE5 (file.c:71-75). No change written.
- Undelete (`undelete`, check.c:849-881) needs an explicit user choice; not part of `-a`.

## fsck: . and .. (missing, wrong cluster, wrong place)
- `scan_dir` (check.c:966-986): for a non-root directory with a nonzero start cluster, the first two entries go through `handle_dot(., 0)` and `handle_dot(.., 1)`. `.` must start at the directory's own cluster; `..` at the parent's cluster, 0 if the parent is the root or the FAT32 root cluster (check.c:366-380).
- `handle_dot` (check.c:361-448) fails when the entry lacks `ATTR_DIR`, or the cluster differs, or the 11 name bytes differ:
  - slot holds a free entry: `-a` default 1 "Creating" (check.c:385-397; choice 2 drops the parent); `conjure` zeroes the entry, writes the name, start and attr = `ATTR_DIR` (check.c:441-447).
  - name equal to the dot name but start or attr wrong: "Invalid '.' entry ... Fixing." with no choice: `MODIFY_START` and `MODIFY(attr, ATTR_DIR)` (check.c:400-404); other attribute bits are cleared.
  - another name in the slot: `-a` default 3 "Moving entry down" (check.c:406-428): copied to the first free slot (`scan_free_entry` check.c:339-359; none found: "No free entry found." and the slot is left as is), then `conjure`.
  - a correct dot with `lcase` bit 0x20: "clearing", written (check.c:431-437).
- The root has no dot check (`scan_dir` is not run for the FAT12/16 root; `this->offset` 0 for the FAT32 root, check.c:966). A stored `.` or `..` in the root is an ordinary entry: `bad_name` flags it ('.' is a bad character, check.c:148) and `-a` auto-renames it (`FSCK0000000` form).
- A directory whose start cluster is 0 skips the dot check (check.c:966) and is deleted by `check_file` (see directory section).
- Extra dot entries after the first two: ordinary entries, flagged and auto-renamed.

## fsck: short-name characters, lower case, spaces, case bits, collisions
- `bad_name` (check.c:145-209) returns bad for: no long name and `lcase & 0x20` (check.c:157-159; with an LFN, ok, 163-164); any byte < 0x20 (except a 0x05 lead) or 0x7F (167-168); any byte in `*?<>|"\/:.` (148; Atari `*?\/:`); first byte ' ' (175-176); with `no_spaces_in_sfns` (set by an option not traced: `unobserved`) a space followed by a non-space in base or extension (178-198). Bytes >= 0x80 are accepted, only Atari rejects them (200-208). Lower-case bytes are accepted. The case bits 0x08/0x10 are never read; only 0x20 is.
- The synthetic FAT32 root entry is exempt (check.c:153-154); volume entries are not name-checked (check.c:689).
- Bad name: `-a` default 3 "Auto-renaming it" (check.c:693-710). `auto_rename` (check.c:255-299) writes `FSCK` plus 7 digits (first unused in the directory), removes the entry's LFN slots (`lfn_remove`: zeroed entries with 0xE5 first, check.c:211-225), and when `lcase & 0x20` was set clears it and clears the DIR and VOLUME attribute bits (check.c:277-283).
- Duplicates (check.c:715-766): identical 11 name bytes among non-volume entries of one directory: `-a` default 6 "Auto-renaming second" (check.c:726-762). Long names and case-insensitive collisions are never compared.
- Many bad entries: `good + bad > 4 && bad > good/2` in a non-root directory: message; `-a` default 2 "Not dropping it in auto-mode"; the root says "Not dropping root directory" (check.c:671-685).

## fsck: LFN slots (ordinal sequence, last-slot bit, checksum, orphans, deleted slots, padding)
Parser state is global (`lfn_slot`, `lfn_checksum`, `lfn_offsets`, lfn.c:54-58). `add_file` sends entries with `attr == 0x0F` exactly (`VFAT_LN_ATTR`, fsck.fat.h:39; check.c:928) to `lfn_add_slot`; the next non-slot entry calls `lfn_get` (check.c:933). Slot number is `id & 0x1f`, start flag `id & 0x40` (lfn.c:48-49, 203).
- New start inside an old name: "A new long file name starts within an old one"; `-a` default 2, leave (lfn.c:212-250); the earlier partial name is abandoned in memory.
- Slot outside a sequence without the start bit: "Long filename fragment ... outside a LFN sequence"; default 2: `lfn_reset`, left on disk (lfn.c:256-291).
- Unexpected sequence number: default 2: leave, the name so far is ignored (lfn.c:292-333).
- Checksum differs between slots: "Checksum in long filename part wrong"; default 2: leave, continue with the first slot's checksum (lfn.c:335-360).
- Reserved byte != 0: `-a` default 1 "Fix", writes 0 (lfn.c:371-382). First-cluster field != 0: default 1, writes 0 (lfn.c:383-394). These two are real repairs under `-a`.
- Unfinished name when the short entry comes (`lfn_slot != 0`): "Unfinished long file name"; default 2: dropped, short entry used (lfn.c:418-462).
- Short-name checksum versus the slots (`lfn_get`, lfn.c:464-504): "Wrong checksum for long file name"; the non-interactive value passed is 9 (lfn.c:482), which matches no `switch` case (1, 2, 3): nothing is written and the long name stays attached to the short entry (lfn.c:506-509). `-a` reports it and leaves the slots unchanged; the `-n` run after it reports it again.
- Orphaned name (still pending when a free entry or the end of a directory comes, `lfn_check_orphaned` lfn.c:512-529; called at check.c:925, 995, 1047 and lfn.c:206-207): "Orphaned long file name part"; `-a` default 1 "Auto-deleting": slots overwritten by zero entries with 0xE5 first (`clear_lfn_slots`, lfn.c:158-173).
- Deleted LFN slot (id 0xE5): `IS_FREE`, so it is a free entry (check.c:924) and never reaches `lfn_add_slot`; it ends a pending name as orphaned.
- Padding after the terminator, length over 255, unpaired surrogates, 0xFFFF fill: not validated. `cnv_unicode` (lfn.c:102-141) converts for display only (`wcstombs` in the locale; unmappable characters as `:xxx` in a 64-symbol alphabet, lfn.c:60-69, 126-136); conversion stops at the first 0x0000 (`UNTIL_0`, lfn.c:507). Up to 31 slots are accepted (buffer `(slot*13+1)*2`, lfn.c:253); no 255 limit.

## fsck: attribute combinations (directory and volume bits, volume label in a subdirectory, reserved bits 0x40 and 0x80)
- Reserved bits 0x40/0x80: never checked. The only attribute tests are `ATTR_DIR`, `ATTR_VOLUME` and equality with 0x0F (check.c:382, 459, 528, 632, 689, 716, 720, 928, 1018). An entry of 0x4F or 0x8F is not a slot; it is a normal entry whose name bytes come from slot data and will probably be flagged by `bad_name` and renamed under `-a`.
- `ATTR_VOLUME` entries in any directory are exempt from `bad_name` and the duplicate test (check.c:689, 716, 720) but go through `check_file` (start and size rules). No report for a label in a subdirectory or a second label (the root label sync in boot.c:640-745 and `check_label` belong to the label trace: `unobserved` here).
- `ATTR_DIR|ATTR_VOLUME` (0x18): `subdirs` recurses (it tests `ATTR_DIR` only, check.c:1018) and `check_file` handles it as a directory. Not reported as a combination.

## fsck: directory size, chain, zero first cluster, FAT12/16 root count, FAT32 root
- Directory with nonzero size field: "Directory has non-zero size. Fixing it." writes 0, no choice (check.c:459-464).
- Subdirectory with first cluster 0: "Start does point to root directory. Deleting dir." writes 0xE5 into the name; the LFN slots are not removed there (check.c:465-470).
- Start equal to the containing directory's or its parent's cluster: "Deleting entry" (0xE5, start 0) (check.c:471-491).
- Start cluster 1: "Bad start cluster 1. Truncating file" -> start 0; FAT32 root: `die` (check.c:493-499). Start >= `data_clusters + 2`: start 0; FAT32 root: `die` (check.c:500-510).
- Chain walk (check.c:511-631): a free or bad cluster: "Contains a free/bad cluster. Assuming EOF"; the previous cluster is set to EOF, or start to 0 when the first cluster is bad; FAT32 root with a bad first cluster: `die` (check.c:517-527). A cluster shared with another file: `-a` default 2 truncates the second (check.c:539-625). Loop handling in `test_file` (check.c:789-847): `unobserved` (not read).
- Directories are read to the chain end (check.c:987-994); no check of chain length against anything else.
- FAT12/16 root: `RootEntCnt` entries are read (check.c:1043); the data start is rounded up to whole sectors (boot.c:466-468); no refusal for a count that is not a multiple of the entries per sector (boot.c:465-471 has none).
- FAT32 with `root_cluster == 0` and `root_entries != 0`: warning "FAT32 root dir not in cluster chain!" and the old-style root is used (boot.c:483-492; text after line 492 not read).
- FAT32 root chain: via the synthetic entry; the `die` cases are above, other chain errors are fixed as for any directory.

## fsck: file size against chain length
- `check_file` counts `clusters` along the chain (check.c:511-631). Chain longer than the size (non-directory): at a cluster where `size <= clusters * cluster_size`: "File size is N bytes, cluster chain length is > M bytes. Truncating file to N bytes." `truncate_file` ends the chain and frees the rest (check.c:528-538, 237-253); a size-0 file with a chain loses the whole chain and gets start 0.
- Chain shorter than the size: after the loop, "File size is N bytes, cluster chain length is M bytes. Truncating file to M bytes." writes `size = clusters * cluster_size` (check.c:632-642). Both repairs are made under `-a` with no choice.
- Size above 0 with start 0: `clusters` stays 0, so the size is written as 0 (check.c:512, 632-642).
- Directories are exempt (check.c:528, 632).

## fsck: times and dates, tenths byte
- No check of any time, date or tenths field in `check.c`. They appear only in `file_stat` for display (month clamped to 1..12, day to >= 1, hours to 23, minutes to 59, seconds to 59; check.c:120-142). Month 0 or 13, day 0, seconds field 30+, tenths above 199: not reported, not fixed. `ctime_cs`, `cdate`, `ctime`, `adate` are never read.

## fsck: code page and DBCS bytes in short names
- Bytes 0x80-0xFF in short names are accepted (check.c:200-208, except Atari). No DBCS lead/trail handling: each byte is tested alone for the < 0x20, 0x7F and bad-character tests, so a DBCS trail byte in the ASCII range that is a bad character (e.g. 0x5C, 0x7C) gets the entry flagged and auto-renamed under `-a`. Display only: `put_char` -> `dos_char_to_printable` (file.c:41-53; charconv.c:225-237, 353-356), codepage from `init_conversion` (charconv.c:197-210). Nothing is written from the conversion.

## Unobserved list
1. fsck `-n`: whether `fs_write` is suppressed (io.c not read); which of fsck.fat.c:141-142/173-174 is `-n`.
2. fsck option that sets `no_spaces_in_sfns`.
3. fsck `next_cluster` end handling and the `test_file` loop repair.
4. Linux: VFS `dir_emit` on names over 255 bytes; `utf16s_to_utf8s` surrogate handling; page-cache read of an unmapped block (size > 0, start 0); iso8859-1 `uni2char` table.
5. Linux: whether `fat_fill_super` refuses a FAT32 root cluster of 0 or out of range before `fat_read_root`.
6. Linux: NLS module build config (cp437, iso8859-1, cp9xx).
7. msdos `.`/`..` handling through the VFS.
8. fsck root volume label count and sync (outside this trace).
