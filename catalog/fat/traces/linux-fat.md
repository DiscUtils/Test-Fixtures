# Trace: linux-fat (the linux v7.3 driver as a writer)

Source: `linux` v7.3, `fs/fat/` unless a path says otherwise. Pointers are `<file>:<line> <symbol>`; `msdos_fs.h` is
`include/uapi/linux/msdos_fs.h`. "vfat" means the `vfat` mount (`isvfat`), "msdos" means the `msdos` mount. `unobserved` means the code
read does not settle it. The driver is a writer on an existing image, not an image creator: it makes no base image, so there are no
`base:` sections. The unit was run by reading only; no driver was run.

## Common: how a write reaches the disk

- Directory entries and slots are edited in the buffer cache and written back later (`mmb_mark_buffer_dirty`, dir.c:1055, 1398).
  They are written at once only with `dirsync` or `sync` (`IS_DIRSYNC`) or, for msdos create/mkdir/rmdir, with the `flush` option
  (inode.c:1930-1938 `fat_flush_inodes`; namei_msdos.c:307). The time of write-back is `unobserved`.
- The size, attributes, first cluster and times of a file or directory entry are written by `__fat_write_inode` (inode.c:891-950),
  not by create. Create writes size 0 (namei_vfat.c:648; namei_msdos.c:251).
- Every directory entry the driver writes is a 32-byte `msdos_dir_entry`; first cluster = `start` (low 16) and `starthi` (high 16)
  by `fat_set_start` (fat.h:300-304). `starthi` is written on every FAT type, FAT12/16 included. On read it is used only on FAT32
  (fat.h:291-298 `fat_get_start`).
- `fat_valid_entry` accepts only entries `2 <= n < max_cluster` (fat.h:388), so the driver never reads or writes FAT entry 0 or 1
  (FAT entry 1 bits are never touched; the dirty state is the boot sector byte, see `operation: mount state byte`).
- Mount options and defaults: `fat_init_fs_context` (inode.c:1955-1977). vfat: `shortname=` is `DISPLAY_WINNT|CREATE_WIN95` (`mixed`),
  `rodir=0`; msdos: `shortname=0`, `rodir=1`. Both: `check=n` (`name_check='n'`), `numtail=1`, `tz_set=0`, `errors=remount-ro`,
  `usefree=0`, `utf8` = `CONFIG_FAT_DEFAULT_UTF8` (value `unobserved`), `codepage` = `fat_default_codepage` and iocharset
  `fat_default_iocharset` (values `unobserved`).
- On an internal error (`fat_fs_error`), `errors=remount-ro` sets `SB_RDONLY` (misc.c:37-40); later writes fail. `errors=panic` and
  `continue`: misc.c:21-41 (only the remount-ro branch was read).

## operation: create file (vfat)

- Path: `vfat_create` (namei_vfat.c:756) -> `vfat_add_entry` (654) -> `vfat_build_slots` (577) -> `xlate_to_uni` (508),
  `vfat_is_used_badchars` (220), `vfat_create_shortname` (325) -> `fat_add_entries` (dir.c:1321) -> `fat_build_inode`
  (inode.c:594) -> `fat_fill_inode` (513).
- Guards: `vfat_striptail_len` removes trailing dots; a name that is all dots gives length 0 and `-ENOENT` (namei_vfat.c:662-664);
  a bad character or a trailing space gives `-EINVAL` (201-207, 228-229); more than 255 UTF-16 units gives `-ENAMETOOLONG`
  (523, 555); `baselen == 0` gives `-EINVAL` (402-404); a short name already in the directory with the same 8.3 form gives
  `-EEXIST` (446-447, only in the no-LFN branch).
- Writes: one run of free entries found by `fat_add_entries` (see `operation: directory grows`): the LFN slots (if any), then one
  8.3 entry. Entry content:
  - `name` = `msdos_name` (11 bytes, padded with spaces); `attr` = `ATTR_ARCH` (0x20) for a file, `ATTR_DIR` (0x10) for a directory
    (namei_vfat.c:641); no hidden or system bit;
  - `lcase` = the case bits chosen by `vfat_create_shortname` (see `option: shortname=`);
  - `time` and `ctime` = the same 2-second time; `date`, `cdate` and `adate` = the same date; `ctime_cs` = tenths (644-646);
  - first cluster = the `cluster` argument: 0 for a file, the new cluster for a directory (647); `size` = 0 (648).
- Time source: `current_time(dir)` (767), converted by `fat_time_unix2fat` (see `operation: times`).
- The parent directory's mtime is set by `fat_truncate_time(dir, ts, FAT_UPDATE_CMTIME)` (680) and written later by
  `__fat_write_inode` into the parent's own entry (the root has no entry: misc.c:322, inode.c:902-906).
- An empty file has first cluster 0 and size 0 until data is written (`fat_chain_add` sets it, misc.c:150-153).

## operation: create file (msdos)

- Path: `msdos_create` (namei_msdos.c:266) -> `msdos_format_name` (19) -> `fat_scan` -> `msdos_add_entry` (230) -> `fat_add_entries`.
- Guards: see `option: check=` (msdos name rules). A name that already exists in the 8.3 form gives `-EINVAL` (284-288).
- Writes: one 8.3 entry, no LFN. `attr` = `ATTR_ARCH`, plus `ATTR_HIDDEN` if the name began with `.` (and `dotsOK`, since without it
  the leading dot is refused) (241-242, 282); `lcase` = 0 (243); `time`/`date` from `ts`; `ctime`, `ctime_cs`, `cdate`, `adate` = 0
  (245-247); first cluster 0; `size` 0.
- Later `__fat_write_inode` writes `ctime`/`cdate`/`adate` only when `isvfat` (inode.c:937-944), so an msdos volume leaves them 0.

## operation: create directory (mkdir)

- Path (vfat): `vfat_mkdir` (namei_vfat.c:849) -> `fat_alloc_new_dir` (dir.c:1173) -> `vfat_add_entry(... is_dir=1, cluster)`.
  msdos: `msdos_mkdir` (namei_msdos.c:348) -> same `fat_alloc_new_dir` -> `msdos_add_entry`.
- Order: the cluster is allocated and its content written first, then the parent entry is added (so a failed add frees the cluster:
  namei_vfat.c:887-888, namei_msdos.c:400-401).
- `fat_alloc_new_dir` writes the new cluster: one cluster from `fat_alloc_clusters(dir, &cluster, 1)` (see `operation: allocate
  clusters`); first sector: entry 0 `.` (`MSDOS_DOT`, 11 bytes), entry 1 `..` (`MSDOS_DOTDOT`), both `attr` = `ATTR_DIR`, `lcase` 0,
  `time`/`date` = `ts`, `size` 0 (dir.c:1201-1206, 1219).
  - vfat: `ctime`, `ctime_cs`, `adate`, `cdate` = the same `ts` values for both entries (1207-1211).
  - msdos: `ctime`, `ctime_cs`, `adate`, `cdate` = 0 (1212-1216).
  - `.` first cluster = the new cluster; `..` first cluster = `MSDOS_I(dir)->i_logstart` (1217-1218). For the root directory
    `i_logstart` is 0 (inode.c:1374), also on FAT32. So `..` of a directory directly under the root has cluster 0, never the FAT32
    root cluster number.
  - the rest of the first sector is zeroed (1220); the other sectors of the cluster are zeroed by `fat_zeroed_cluster` (1121-1171,
    called at 1225), so the end-of-directory marker is the first byte of entry 2 (0x00).
- The parent entry's `size` is written as 0 for any directory (inode.c:928-929). The parent link count rises (`inc_nlink`, in-memory).

## operation: directory grows

- Path: `fat_add_entries` (dir.c:1321-1466). Stage 1 scans the directory from its start for the first run of `nr_slots`
  consecutive free entries; an entry is free when its first byte is 0x00 or 0xE5 (`IS_FREE`, msdos_fs.h:53; dir.c:1345). Entries
  freed by an earlier delete are reused.
- Guards: the scan stops with `-ENOSPC` when the position reaches `FAT_MAX_DIR_SIZE` (65536 entries = 2 MiB, msdos_fs.h:33-34;
  dir.c:1342); the FAT12/16 root directory (`dir->i_ino == MSDOS_ROOT_INO` and not FAT32) cannot grow and gives `-ENOSPC`
  (1370-1372); a subdirectory with start cluster 0 gives `-EIO` (1373-1377); an allocated entry after a 0x00 entry (end marker
  seen) gives `-EIO` ("allocated dir entry found after end-of-directory marker", 1357-1363).
- Stage 2: if the free run is shorter than `nr_slots` at the end of the chain (the run sits at the end), the first `free_slots`
  slots go into it; the LFN slots are written first, then the 8.3 entry last (1384-1414).
- Stage 3 (growth): the rest goes into new cluster(s): `fat_add_new_entries` (1238-1319). Number of clusters = ceil(size / cluster
  size), at most 2 (1254-1256: one 512-byte cluster cannot hold 21 slots). Clusters come from `fat_alloc_clusters`; the slots are
  copied to the start of the first new cluster; the rest of that sector and every other sector of the cluster(s) are zeroed
  (1296, 1303 `fat_zeroed_cluster`); then `fat_chain_add` (misc.c:107) links the new cluster to the end of the directory chain
  (the old last entry is rewritten with the new cluster number, the new cluster already holds EOF) (dir.c:1435).
  If the directory had no chain (`i_start == 0`; only the FAT12/16 root, which is refused above) it would set the start cluster.
- Directory size in memory grows by whole clusters (1445). On disk the directory's own entry keeps `size` 0.
- A new LFN set that straddles a sector boundary is split across the buffers (1395-1414); a set that straddles a cluster boundary
  where the next cluster is not free is handled by stage 3 as above (the first `free_slots` slots into the old run, the rest into
  the new cluster).

## operation: LFN slots (vfat)

- `vfat_build_slots` (namei_vfat.c:577-652). If `vfat_create_shortname` returns 1 (a name that needs no LFN), no slot is written
  (`nr_slots` = 1) and the entry is the 8.3 entry alone (613-617). Otherwise:
  - the name is UTF-16LE (`xlate_to_uni`), followed by one 0x0000 terminator when its length is not a multiple of 13, then 0xFFFF
    fill up to a multiple of 13 (560-571). A name whose length is a multiple of 13 has no terminator and no fill.
  - count = padded length / 13 (622), at most 20; 13 characters per slot: `name0_4` (5), `name5_10` (6), `name11_12` (2) (630-632).
  - per slot: `id` = ordinal (1 for the slot with the first 13 characters), `attr` = `ATTR_EXT` (0x0F), `reserved` = 0, `start` (first
    cluster) = 0, `alias_checksum` = `fat_checksum` of the 11-byte 8.3 name (627; fat.h:241-249). Checksum is computed on the name
    after the 0x05 substitution and any `~n` tail.
  - the slot with the highest ordinal gets `id |= 0x40` (634). On disk the slots are in order of descending ordinal (highest first),
    then the 8.3 entry (623-635).
- LFN written even for a name in 8.3 form when it has mixed case that the `shortname=` mode cannot hold in the case bits.

## option: shortname=

- Parse: `fat_param_shortname` (inode.c:1171-1177): `lower` = `DISPLAY_LOWER|CREATE_WIN95`; `win95` = `DISPLAY_WIN95|CREATE_WIN95`; `winnt` =
  `DISPLAY_WINNT|CREATE_WINNT`; `mixed` = `DISPLAY_WINNT|CREATE_WIN95`. vfat only (`vfat_param_spec`, 1181). `nocase` on vfat sets
  `DISPLAY_WIN95|CREATE_WIN95` (1226-1228). Default `mixed` (1961). The DISPLAY bits affect reads only.
- Write effect: only the CREATE bit matters, in `vfat_create_shortname` (namei_vfat.c:445-464) and only when the name is "a valid 8.3
  name" (`is_shortname`, base and extension valid):
  - `CREATE_WIN95` (`lower`, `win95`, `mixed`): returns `base.upper && ext.upper`: 1 (no LFN; name stored as 8.3 only, `lcase` 0)
    only when no lower-case letter occurs in base or extension. Any lower-case letter, or a mix, gives 0: an LFN set is written with
    the upper-cased 8.3 name and no `~n` tail, `lcase` = 0.
  - `CREATE_WINNT` (`winnt`): when base and extension are each all upper or all lower (a part without letters counts as both):
    returns 1 (no LFN) and sets `lcase` bit 0x08 (`CASE_LOWER_BASE`) if the base is lower case, 0x10 (`CASE_LOWER_EXT`) if the
    extension is lower case (454-458; msdos_fs.h:49-50). A mixed-case part gives 0 (LFN, `lcase` 0).
  - msdos mounts: `shortname` is 0 and `vfat_create_shortname` is not used.
- A character >= 0x7F in the codepage, or a multi-byte character, clears both `upper` and `lower` (299-302, 311-314), so such a
  name is stored with an LFN (return 0) and, if it fits 8.3, no tail.

## option: numtail (mount option nonumtail)

- Parse: `nonumtail` (and `nonumtail=bool`) sets `numtail = 0` (inode.c:1324-1328); default 1 (1970). vfat only.
- Effect, `vfat_create_shortname` (namei_vfat.c:466-504), reached when the name is not a valid 8.3 name (too long, bad/replaced
  characters, extra dots, unconvertible characters):
  - `numtail == 0`: if the basis name (8 characters of base, 3 of extension, upper-cased) is not yet in the directory, it is used
    with no tail (467-468: return 0 with `name_res` as is). If it exists, the tail search below runs anyway.
  - `numtail == 1` (default): the basis name always gets a tail.

## operation: short name for a long name (basis name and ~n tail)

- Basis: `vfat_create_shortname` (namei_vfat.c:325-505). Extension = text after the last dot; no extension when the last dot is the
  last character, or when everything before it is only dots/spaces ("...test" has no extension) (343-376). Leading dots and spaces
  and all embedded dots/spaces are dropped (`vfat_skip_char`, 215-218; `to_shortname_char` 281-284, marks `valid = 0`);
  `[ ] ; , + =` become `_` and mark `valid = 0` (285-289); a character the codepage cannot encode becomes `_` and marks `valid = 0`
  (291-295). Other characters are upper-cased with `nls_toupper(nls_disk)` (304) and may have a multi-byte form.
  Base is cut at 8 bytes, extension at 3; going over sets `is_shortname = 0` (396-399, 414-416, 422-425). Names are converted with the
  disk codepage `nls_disk` (`codepage=`; `vfat_build_slots` passes `sbi->nls_disk`, 609), not with `iocharset`.
- A first byte 0xE5 is stored as 0x05 (432-434).
- Tail (`numtail`): `~1`..`~9` (483-487) go after the first `numtail_baselen` bytes: 6, or fewer when a multi-byte character would
  straddle byte 6 (378-389, 478-482) (a base of 6 bytes or fewer keeps its length). The first tail whose 11-byte name is not found in
  the directory (`vfat_find_form` -> `fat_scan`) is used.
- If `~1`..`~9` are all taken: a random form: base shortened to `numtail2_baselen` (2, or 1 for a 2-byte character at byte 2)
  followed by 4 hex digits of `jiffies` (`"%04X"`, decremented by 11 per retry) and `~` plus a digit `'1' + ((jiffies >> 16) & 7)`
  (489-503). The exact value depends on `jiffies`: `unobserved` (not reproducible).
- Name is stored as `base` + spaces to 8 + `ext` + spaces to 11 (441-443).
- Result code: 0 (an LFN set is written, with this name as the alias), 1 (only for a valid 8.3 name, see `option: shortname=`),
  `-EEXIST`, or `-EINVAL`.

## option: iocharset= / utf8 / uni_xlate / codepage=

- `iocharset=` (vfat only, inode.c:1304-1308) loads `nls_io` at mount (1835-1841, mount fails if it is missing). `codepage=` loads
  `nls_disk` as `cp<N>` (1827-1832). Both are mount-time.
- Long name (`xlate_to_uni`, namei_vfat.c:508-575): with `utf8` (`utf8=1`), input bytes are converted as UTF-8 to UTF-16
  (`utf8s_to_utf16s`, host endianness) and `iocharset` is not used for the conversion (it still supplies the upper/lower-case tables:
  inode.c:1834 comment); a bad sequence returns the negative error of `utf8s_to_utf16s`; more than 255 units gives `-ENAMETOOLONG`
  (519-525). Without `utf8`, each character goes through `nls_io->char2uni` (a character that does not convert gives `-EINVAL`, 546-549).
  With `uni_xlate`, a `:xxxx` sequence (colon plus 4 hex digits) is stored as that 16-bit unit (531-543; a short sequence or non-hex gives
  `-EINVAL`). The result is stored in the LFN slots as UTF-16LE (`fatwchar_to16`, fat.h:306-).
- 8.3 name: always `nls_disk->uni2char` of the UTF-16 units; see `operation: short name for a long name`.
- msdos: no UTF-16; names are single-byte as given (`msdos_format_name` works on bytes).

## option: check=

- Parse: `check=` `relaxed|r`, `normal|n`, `strict|s` -> `name_check` `'r'`, `'n'`, `'s'` (inode.c:1082-1090, 1216-1218); default `'n'` (1967).
- vfat: `name_check` chooses only the dentry operations at mount: `'s'` = `vfat_dentry_ops` (case-sensitive lookup compare), otherwise
  `vfat_ci_dentry_ops` (case-insensitive) (namei_vfat.c:1192-1199). It does not change the name written by `vfat_build_slots`
  or `vfat_create_shortname` (no use of `name_check` in 325-652). Whether `fat_scan`/`fat_search_long` compare case: `unobserved`
  (dir.c lookup code not read).
- msdos (`msdos_format_name`, namei_msdos.c:19-119; the 8.3 name is built directly from the given name):
  - `'r'`: the `bad_chars` list `* ? < > | "` (15) is not checked (51, 90); `'n'`: it is refused with `-EINVAL`;
    `'s'`: also refuses `+ = , ;` and space (`bad_if_strict`, 16), refuses upper-case letters (55, 102), refuses a base longer than 8
    or an extension longer than 3 (76-81, 112-113) and a second dot (98-99).
  - always refused: bytes < 0x20, `:` and `\` (57, 95); a name ending in a space in base or extension (74-75, 110-111).
  - a leading dot is refused unless `dotsOK` (35-41); with `dotsOK` the dot is removed and `ATTR_HIDDEN` is set (namei_msdos.c:282).
  - a name over 8 base bytes (not strict): the base is cut at 8 and the rest up to the dot is dropped (82-83); the extension is cut at 3
    (87); no `~n` tail is ever made (so two long names can collide into the same 8.3 name: second gives `-EINVAL`, 284-288).
  - lower-case letters are upper-cased unless `nocase` (72, 105-106). With `nocase` they are stored as given and `lcase` stays 0.
  - a first byte 0xE5 is stored as 0x05 (67-68).

## option: tz= / time_offset=

- Parse: `time_offset=N` minutes, refused at mount outside -1440..1440 with `-EINVAL` (inode.c:1273-1274); sets `tz_set = 1`.
  `tz=UTC` sets `tz_set = 1`, `time_offset = 0` (1278-1281, 1092-1095). Without either, `tz_set = 0` and the offset is
  `sys_tz.tz_minuteswest` (the kernel's timezone setting, `unobserved` on the build host).
- Conversion: `fat_tz_offset` = `(tz_set ? -time_offset : sys_tz.tz_minuteswest) * 60` seconds (misc.c:201-206). Written FAT time =
  UTC converted by `time64_to_tm(ts, -fat_tz_offset)` (252), so the stored local time = UTC + `time_offset` minutes.
- Range: year < 1980 writes time 0 and date 0x0021 (1980-01-01), tenths 0; year > 2107 writes 23:59:58 (`time` 0xBF7D) with date
  0xFF9F (127-12-31) and tenths 199 (misc.c:255-268).

## operation: times (what is stored, per field)

- `fat_time_unix2fat` (misc.c:248-281): `time` = h<<11 | m<<5 | (s>>1); `date` = (year-1980)<<9 | month<<5 | day; tenths
  `time_cs` = `(tv_sec & 1) * 100 + tv_nsec / 10000000`, so 0..199 (units of 10 ms) (280). Callers that pass `NULL` write no tenths.
- At create (vfat): mtime, creation time, creation date, creation tenths and access date all come from one `current_time` value
  (namei_vfat.c:643-646); the access date is the date only (no time field exists). msdos: only mtime (namei_msdos.c:244-249).
- Later `__fat_write_inode` (inode.c:934-943): `time`/`date` = inode mtime; vfat also `adate` = atime date, and
  `ctime`/`cdate`/`ctime_cs` = `i_crtime` (the creation time read back when the inode was built: inode.c:574-575). The mtime
  is truncated to 2 seconds (`fat_timespec64_trunc_2secs`, misc.c:284-287; `fat_truncate_time`, 316-339); the atime is truncated
  to a local-day boundary (`fat_truncate_atime`, 292-304). The root has no times (misc.c:322, inode.c:1378-1379).
- Which operations update mtime: data write/expand (`fat_cont_expand` file.c:230, truncate `fat_free` file.c:333), adding or removing
  an entry in a directory (namei_vfat.c:680; dir.c:1111 sets atime and mtime of the directory), `utime`/`setattr` (file.c:596-599).
  `unlink`/`rmdir` also stamp the removed inode (namei_vfat.c:814, 840), which no longer has an entry.
- Creation time of an existing entry is not changed by the driver after create (`i_crtime` is only read: inode.c:574).
  The atime update policy (`noatime`, `relatime`): `unobserved` (VFS); `SB_NODIRATIME` is forced (inode.c:850), and msdos also
  `SB_NOATIME` on remount (850).
- `allow_utime` only affects who may set times (file.c:496-511).

## operation: delete (unlink / rmdir)

- Path: `vfat_unlink` (namei_vfat.c:823) / `vfat_rmdir` (787) / `msdos_rmdir` (namei_msdos.c:312) -> `fat_remove_entries` (dir.c:1069-1118).
  rmdir first checks `fat_dir_empty` (error if not empty; not read).
- Writes: the first byte (`name[0]`) of the 8.3 entry is set to 0xE5 (`DELETED_FLAG`), then of each preceding LFN slot, working
  backwards (dir.c:1085-1089); slots in another buffer are handled by `__fat_remove_entries` (1034-1067, same 0xE5 write). Only byte 0
  of each entry changes: the remaining bytes of the 8.3 entry (attributes, times, first cluster, size) and of the slots (checksum,
  characters) stay. The end-of-directory marker is not moved: a deleted last entry stays 0xE5 followed by 0x00 entries.
- The data chain is not freed here: the inode is detached (`fat_detach`, namei_vfat.c:815, 841); `clear_nlink`. When the inode is
  evicted with `i_nlink == 0`, `fat_evict_inode` (inode.c:688-693) calls `fat_truncate_blocks(inode, 0)` -> `fat_free(inode, 0)`
  (file.c:382-399, 313-380): `i_start` = 0, ARCH set in the in-memory attributes, mtime updated, then `fat_free_clusters` (see
  `operation: free a chain`). Because the inode has no `i_pos` after detach, `__fat_write_inode` returns without writing
  (inode.c:909-911): the deleted entry keeps its old first cluster and size on disk.
- The removed entry's directory gets `FAT_UPDATE_ATIME | FAT_UPDATE_CMTIME` (dir.c:1111).
- Freed data clusters are not zeroed.

## operation: rename (vfat)

- Path: `vfat_rename2` (namei_vfat.c:1163) -> `vfat_rename` (932) or `vfat_rename_exchange` (1062). Flags other than
  `RENAME_NOREPLACE` and `RENAME_EXCHANGE` give `-EINVAL` (1167-1168).
- Rename to a new name (no existing target): `vfat_add_entry(new_dir, new name, is_dir, 0, ...)` builds a new 8.3 entry and LFN slots
  from the new name with its own basis name and tail (see `operation: short name`), first cluster 0 (969-974); then the moved
  inode is attached to the new position and `__fat_write_inode` (via `vfat_sync_ipos`, 904-910) fills the new 8.3 entry with the
  inode's attributes, size, first cluster, mtime (unchanged by rename), access date and creation time/tenths (`i_crtime`)
  (inode.c:927-944); finally the old entry and its slots get 0xE5 (`fat_remove_entries`, 993). The 8.3 alias can differ from the old
  one (a new `~n`).
- Rename onto an existing target: no new entry. The target's old directory entry (its own name and slots, including the old 8.3
  alias and its case) is reused: the moved inode is attached to its `i_pos` (966-967, 977-978) and `__fat_write_inode` overwrites
  attributes, size, first cluster and times; the name bytes stay the target's. A directory source needs an empty directory target
  (962-965). The old target's chain is freed on eviction (`drop_nlink`, 999-1003).
- Moving a directory to another parent: `..` entry `start`/`starthi` is rewritten to the new parent's `i_logstart` (0 when the new
  parent is the root) (912-921, 983-991); the other `..` fields are not changed.
- The directory mtime of old and new parent: `vfat_update_dir_metadata` (923-930) and `vfat_add_entry` (680).
- Error paths restore the old attachment and, if the data cluster was shared, report `fat_fs_error` (1012-1044).
- `RENAME_EXCHANGE`: swaps the in-memory `i_pos` of the two inodes and rewrites both entries' attributes, size, cluster and times
  (names and slots stay at their positions) (1047-1160).
- msdos rename (`msdos_rename`, namei_msdos.c, after line 400): not read, `unobserved`.

## operation: allocate clusters

- Path: `fat_alloc_clusters` (fatent.c:471-557), from `fat_alloc_new_dir`, `fat_add_new_entries` and `fat_add_cluster`
  (inode.c:104-117).
- Start: `fatent` = `prev_free + 1` (493). `prev_free` starts as `FAT_START_ENT` (2) (inode.c:1696) or, on FAT32 with a valid FSInfo
  (both signatures right), the FSInfo `next_cluster` (1726-1737; `fsinfo` 0x41615252 / 0x61417272, msdos_fs.h:83-86). It is then reduced
  modulo `max_cluster` and raised to at least 2 (inode.c:1805-1807). So the first allocation looks at cluster `prev_free + 1` (3 when
  there is no FSInfo hint), not at 2 (by code reading; not run). The search wraps to 2 at `max_cluster` (495-496).
- Guards: when `free_clusters` is known and `free_clus_valid` (set at mount only with `usefree`, inode.c:1734-1735, or after a
  full scan) and below the count wanted: `-ENOSPC` (483-487). Nothing free after a full pass: `free_clusters = 0`, valid, `-ENOSPC` (535-538).
- Each free entry found (value 0, `FAT_ENT_FREE`) is written as end of chain at once (`ops->ent_put(&fatent, FAT_ENT_EOF)`, 508); for
  more than one cluster, the previous entry is rewritten to point to the new one (509-510). `prev_free` = the last cluster found
  (514); `free_clusters--` when known (515-516).
- End-of-chain value per type (`ent_put` with `FAT_ENT_EOF` = `EOF_FAT32`): FAT12 `0xFFF` (fatent.c:160-161), FAT16 `0xFFFF`
  (182-183), FAT32 `0x0FFFFFFF`, and the top 4 bits of the existing FAT32 entry are kept (193; EOF values: msdos_fs.h:75-77).
- Every FAT copy: after the entries are set, `fat_mirror_bhs` (380-413, called at 548) copies each changed FAT sector of copy 0 over the same
  sector of copies 1..`fats`-1 at offset `fat_length * copy` (389-403): the whole sector is copied, so other bytes of that sector in
  the other copies are overwritten. No other FAT sector is written. The driver reads FAT copy 0 only (`fat_start`, fatent.c:30).
  Whether `BPB_ExtFlags` (active FAT, no mirroring) changes this: `unobserved` (fill_super parse not read).
- Single-FAT image (`fats` = 1): no mirroring (loop starts at 1).
- FSInfo is marked dirty (`mark_fsinfo_dirty`, 313-321: FAT32 and read-write only; 542).
- Cluster data: file data clusters are not zeroed here; directory clusters are (see `operation: create directory`).

## operation: link a chain (grow a file)

- Path: write -> `fat_get_block` (inode.c:183) -> `__fat_get_block` (119): allocates a cluster only when the block is the first
  block of a cluster and beyond the allocated blocks (153-158) -> `fat_add_cluster` (104) -> `fat_alloc_clusters` + `fat_chain_add`
  (misc.c:107-174).
- `fat_chain_add`: finds the last cluster of the chain (`fat_get_cluster(FAT_ENT_EOF)`, cache.c:220-284); writes the new cluster number
  into the last entry (`fat_ent_write`, mirrored to all copies) (misc.c:128-141); on error restores the old value (140). For an
  empty file (`i_start == 0`) it sets `i_start` and `i_logstart` (the first cluster is written to the entry at the next
  `__fat_write_inode`) (150-153).
- Size: written from `i_size` in `__fat_write_inode` (inode.c:931), for a regular file.
- Zero-filling of the gap on an expanding truncate and of the unused tail of a partly written cluster is done by the generic
  `cont_write_begin` / `generic_cont_expand_simple` (inode.c:230, file.c:226): content `unobserved` (VFS code, not read).
- `fallocate`: with `KEEP_SIZE` it allocates clusters without changing the size and without zeroing (file.c:283-298); unwritten
  tail clusters are freed again at eviction (`fat_free_eofblocks`, inode.c:662-); without `KEEP_SIZE` it is an expanding truncate
  (file.c:299-304). Other modes: `-EOPNOTSUPP` (275-276); directories: `-EOPNOTSUPP` (279).

## operation: truncate (shrink)

- Path: `fat_setattr` (file.c:517) with `ATTR_SIZE` -> `fat_block_truncate_page`, `truncate_setsize`, `fat_truncate_blocks` (382-399) ->
  `fat_free(inode, nr_clusters)` (313-380), `nr_clusters` = ceil(new size / cluster size) (395).
- Guards: a file with `i_start == 0` returns at once (318-319); if the chain is already shorter or ends exactly (`fat_get_cluster`
  returns EOF, or the next entry is EOF) nothing in the FAT changes (352-353, 357-359).
- `skip == 0` (truncate to 0): `i_start` and `i_logstart` set to 0 (329-330); the entry gets first cluster 0 and size 0 at the
  next `__fat_write_inode`; the whole chain is freed.
- `skip > 0`: the entry of the cluster number `skip - 1` of the chain is written with the end-of-chain value (366, `fat_ent_write`,
  mirrored); the rest of the chain is freed (379).
- Also: `ATTR_ARCH` is added to the in-memory attributes (332) and mtime is updated (333).
- Expanding (`size > i_size`): `fat_cont_expand` (file.c:220-254); mtime is updated (230).

## operation: free a chain

- `fat_free_clusters` (fatent.c:559-639): follows the chain from `cluster`; every entry on it is written 0 (`ops->ent_put(&fatent,
  FAT_ENT_FREE)`, 602); the loop ends at EOF (622). An entry that reads 0 in the chain gives `-EIO` ("deleting FAT entry beyond
  EOF", 577-582). `free_clusters++` when known (603-606).
- Mirrored to all FAT copies (`fat_mirror_bhs`, 614, 629), in batches that fit the buffer array (608-620).
- `discard` option: issues a discard for each contiguous run (584-600). Default off.
- FSInfo dirty when the free count is known (635-636). Freed data is not overwritten.

## operation: FSInfo (what, when)

- Only FAT32 and only a read-write mount: `mark_fsinfo_dirty` (fatent.c:313-321) dirties the `fsinfo_inode` (`MSDOS_FSINFO_INO`). On
  write-back of that inode, `fat_write_inode` (inode.c:956-960) calls `fat_clusters_flush` (misc.c:68-101).
- `fat_clusters_flush`: reads sector `fsinfo_sector` (`BPB_FSInfo`; 1 when the BPB says 0: inode.c:1715-1717); if both signatures
  (`signature1` 0x41615252, `signature2` 0x61417272) are right, writes `free_clusters` (if `sbi->free_clusters != -1`) and
  `next_cluster` = `prev_free` (misc.c:85-95). Nothing else in the sector is written (the 0xAA55 trailer and reserved bytes are not
  touched); wrong signatures: an error message and no write (85-90).
- `free_clusters` is -1 (unknown) unless the FSInfo count was read and was not larger than the cluster count (inode.c:1694-1737, 1802-1803)
  or `statfs` counted it (fat_statfs, 873-877). While unknown the count in the sector is left as it was; `fat_free_clusters` marks it
  dirty only when known (fatent.c:603-606) but `fat_alloc_clusters` always marks it dirty (542), which still writes `next_cluster`.
- Timing: at write-back of the dirty inode and at unmount (`fat_put_super` drops `fsinfo_inode`, inode.c:776); the exact moment
  is `unobserved` (VFS write-back). FAT12/16: no FSInfo, `fat_clusters_flush` returns 0 at once (misc.c:74-75).
- The backup FSInfo (the one in the backup boot sector area) is never written by the driver (`fat_clusters_flush` writes one sector,
  misc.c:67 "Currently only writes 1").

## operation: mount state byte (dirty bit)

- Mount read-write: `fat_fill_super` ends with `fat_set_state(sb, 1, 0)` (inode.c:1880): sector 0 is read, bit 0 (`FAT_STATE_DIRTY` =
  0x01, msdos_fs.h:88) of `fat32.state` (FAT32) or `fat16.state` (FAT12/16) is set, and the sector is written with
  `sync_dirty_buffer` (705-750). Offsets of the fields: from the structs in msdos_fs.h (not traced).
- Unmount: `fat_put_super` calls `fat_set_state(sb, 0, 0)` (770-774) and clears the bit the same way.
- Guards: a read-only mount changes nothing (713-714); a volume already dirty at mount (`sbi->dirty`, taken from the bit at inode.c:1784-1788)
  is left as it is: a warning "Volume was not properly unmounted" at mount, and neither set nor cleared at unmount (716-724). A remount
  between ro and rw: `fat_reconfigure` (845-863) clears the bit when going to ro and sets it (forced) when going to rw.
- Only sector 0 is written. The backup boot sector, FAT entry 1 bits and the `BS_Reserved1`/hard-error bits are not written.
  `fat_set_state` has no other writer in `fs/fat` (checked by search: inode.c only).

## operation: attributes (ioctl, chmod, mount options)

- `FAT_IOCTL_SET_ATTRIBUTES` (`fat_ioctl_set_attributes`, file.c:37-120): `attr &= 0xff & ~(ATTR_VOLUME|ATTR_DIR)`; `ATTR_VOLUME` is
  merged back from the inode and `ATTR_DIR` is set for a directory (61-64). It acts as a chmod (`ia_mode = fat_make_mode(...)`,
  67-75). Refusals: root with `attr != ATTR_DIR` gives `-EINVAL` (78-81); `sys_immutable` with `ATTR_SYS` in the old or new
  attributes without `CAP_LINUX_IMMUTABLE` gives `-EPERM` (83-88). With `sys_immutable`, `ATTR_SYS` sets/clears `S_IMMUTABLE` (106-111).
  Stored: `fat_save_attrs` -> `i_attrs = attr & ATTR_UNUSED` (0x2E: volume, archive, system, hidden), plus `ATTR_RO` kept in `i_attrs`
  only when the mode cannot hold it (fat.h:233-239). Bits 0x40, 0x80 and the NTFS bits are dropped.
- Written to disk by `__fat_write_inode`: `attr` = `fat_make_attrs` = `i_attrs` | `ATTR_DIR` (directory) | `ATTR_RO` if
  `fat_mode_can_hold_ro` and no write bit is left in `i_mode` (fat.h:223-231; inode.c:932).
- `fat_mode_can_hold_ro` (fat.h:192-207): files: when `~fmask` has a write bit; directories: only when `rodir` (vfat default 0, msdos
  default 1: inode.c:1962-1965) and `~dmask` has a write bit.
- `chmod`: `fat_setattr` (file.c:517-606); `fat_sanitize_mode` (458-494) allows only the change of all write bits together; r/x bits
  must stay as they are; otherwise `ATTR_MODE` is dropped silently, no error (577-580). A mode with bits outside `FAT_VALID_MODE` or
  an owner/group change gives `-EPERM` (557-565), turned into success with `quiet` (567-569, 535-537).
- `showexec` and `sys_immutable` affect how existing attributes read into `i_mode` / flags (inode.c:545-559), not what is written;
  `showexec`: a non-`COM/EXE/BAT` file reads without exec bits (inode.c:546-547); `is_exec` itself: `unobserved` (not read).
- Create: no bit except ARCH or DIR is set (vfat); msdos may add `ATTR_HIDDEN` (see `operation: create file (msdos)`). Volume label,
  system and read-only entries are never made by the create paths.
- The driver never writes a volume label entry or the boot sector label (no code in `fs/fat` for it was found by search; not an
  exhaustive proof: `unobserved`).

## operation: boot sector, backup and other FATs: what the driver never writes

- Only sector 0 (state bit), the FAT copies, directory sectors, FSInfo (FAT32 only) and data are written. The boot sector fields and the
  backup boot sector are never rewritten (`fat_set_state` is the only boot sector writer found, inode.c:705-750).
