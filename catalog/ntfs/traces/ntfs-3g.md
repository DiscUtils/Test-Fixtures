# Trace: ntfs-3g as a writer for the boot, dir, meta and log areas (tag 2026.12.17)

All pointers are `ntfs-3g:<path>:<line> <symbol>`. Nothing was run. `unobserved` marks what the code read does not settle. mkntfs layouts and option rules are in `traces/mkntfs.md` and are only pointed at here. Xattr names (`system.ntfs_*`) are set with `setfattr` on a mounted volume.

## boot: cluster, sector and record sizes [an unknown case, NTFS-VAL-BOOT-001, NTFS-VAL-BOOT-002, NTFS-VAL-BOOT-003, an unknown case]

- `mkntfs -F -c <bytes> -s <bytes>` picks cluster and sector size: see `mkntfs.md` headings `mkntfs:-c`, `mkntfs:-s`, `mkntfs: record size and index block size` and `mkntfs: what it writes` (byte 0x0D, 0x40, 0x44).
- Byte 0x0D: a plain count up to 128, else `257 - ffs(n)` (the power-of-two form, NTFS-VAL-BOOT-001), so `-c` above 128 sectors gives the 0xF4..0xFF form. `ntfsprogs/mkntfs.c:4421 mkntfs_create_root_structures`
- Record 1024 and index block 4096, each raised to the sector size. So 0x40 is negative (0xF6) when the cluster is over the record size, positive otherwise (NTFS-VAL-BOOT-003, an unknown case); no option sets the sizes themselves. `mkntfs.c:3607 mkntfs_override_vol_params`
- libntfs-3g as reader accepts 0x0D values 1..128 powers of two and 240..253, bytes/sector 256..4096, cluster size up to `NTFS_MAX_CLUSTER_SIZE`. `libntfs-3g/bootsect.c:61 ntfs_boot_sector_is_ntfs`

## boot: libntfs-3g checks of the boot sector [NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-006, NTFS-INV-BOOT-004, NTFS-DMG-BOOT-007]

- Refused: OEM id wrong, bytes/sector outside 256..4096, a sectors-per-cluster byte outside 1,2,..128 and 240..253, cluster size over `NTFS_MAX_CLUSTER_SIZE`, non-zero reserved BPB fields. A missing 0xAA55 marker is only a debug warning. `libntfs-3g/bootsect.c:61 ntfs_boot_sector_is_ntfs`
- Record and index size bytes (0x40, 0x44): accepted 0xE1..0xF7, or 1,2,4,8,16,32,64; anything else refused. `bootsect.c:61`
- `$MFT` and `$MFTMirr` LCN: refused when <= 0 or equal (`bootsect.c:61`), or greater than the cluster count (equal to the count passes). `bootsect.c` `ntfs_boot_sector_parse`
- Total sectors 0 is refused; a failed seek to the last sector of the volume (truncated image) is refused. Record size must come out a power of two. same function
- All are byte edits of a mkntfs base (`mkntfs.md`).

## boot: volume size and boot copy [NTFS-VAL-BOOT-004, NTFS-INV-BOOT-004, NTFS-DMG-BOOT-007]

- `mkntfs -F <file> <sector-count>` sets a volume smaller than the file; the last sector of that count is taken for the copy (`mkntfs.md` `mkntfs: guards`). The copy is written at the last sector of the count. `ntfsprogs/mkntfs.c:4374 create_backup_boot_sector`
- ntfs-3g mount reads only sector 0; it has no fall-back to the copy (`volume.c:508 ntfs_volume_startup`; the only fall-back found is in ntfsfix).
- `ntfsfix`: a full mount first; on failure `fix_mount` redoes startup and, when the boot sector is inconsistent, tries the copy at the device's last sector, then at the last sector the bad boot sector names, and rewrites sector 0. `ntfsprogs/ntfsfix.c:1440 fix_startup`, `:1288 try_alternate_boot`, `:751 rewrite_boot`
- `ntfsfix` after a mount also copies sector 0 over the last device sector when they differ and the device is larger than the volume. `ntfsfix.c:1361 check_alternate_boot`

## boot: volume label and flags [NTFS-VAL-VOLUME-001, NTFS-VAL-VOLUME-002, NTFS-VAL-VOLUME-003, NTFS-VAL-VOLUME-004; NTFS-INV-VOL-001, NTFS-GRD-VOLUME-006]

- `mkntfs -L` writes the UTF-16LE label; over 128 units fails; none leaves a 0-length resident attribute (`mkntfs.md` `mkntfs:-L`).
- `ntfslabel <dev> <label>` calls `ntfs_volume_rename`; over 128 units is truncated with a message (not refused). `ntfsprogs/ntfslabel.c:474`, `:485`
- `ntfs_volume_rename` adds `$VOLUME_NAME` when missing, else resizes; limit 0x100 bytes; an empty label leaves a 0-length attribute. It never removes the attribute, so NTFS-VAL-VOLUME-003's absent form needs a byte edit. `libntfs-3g/volume.c:1927`
- Mount takes a missing `$VOLUME_NAME` as an empty name; a non-resident one is refused (EIO). `volume.c:946 ntfs_device_mount`
- Volume flags: `ntfs_volume_write_flags` stores `flags & VOLUME_FLAGS_MASK`. `volume.c:1751`. ntfs-3g mount and unmount never set or clear the dirty bit (`ntfsfix.c` porting note near 1670).
- Who sets dirty: `ntfsfix` (sets it unless `-d`, which clears it) `ntfsfix.c:1675`; `ntfsresize` `ntfsresize.c:3026`; `ntfsmove` `ntfsmove.c:909`; mkntfs when the boot copy cannot be written `mkntfs.c:4779`. Other flag bits need a byte edit.

## log: what ntfs-3g does with $LogFile on mount and unmount [NTFS-VAL-LOG-001, NTFS-VAL-LOG-002, NTFS-VAL-LOG-003, NTFS-VAL-LOG-004, NTFS-VAL-LOG-005, a removed case (volume not dismounted cleanly whose restart ...); NTFS-INV-LOG-001, NTFS-GRD-LOG-007, NTFS-GRD-LOG-008]

- ntfs-3g writes no log records. Its only `$LogFile` write is emptying the whole stream with 0xFF. `libntfs-3g/logfile.c:729 ntfs_empty_logfile`, `volume.c:1702 ntfs_logfile_reset`
- The check runs only on a read-write mount (not RDONLY, not FORENSIC). `volume.c:1299`
- Clean test: restart pages only, log record pages ignored. Unclean means a client is in use and `RESTART_VOLUME_IS_CLEAN` is not set. `logfile.c:680 ntfs_is_logfile_clean`
- An all-0xFF log counts as empty and clean. Size under two pages plus the minimum record pages, or no restart page in a non-empty log, fails the check. Of two valid pages the one with the higher LSN is used. `logfile.c:493 ntfs_check_logfile`
- Unclean or unreadable, with `recover` (the default: `src/ntfs-3g.c:4129`; `norecover` turns it off): the log is emptied and the mount goes on, without replay. Without `recover` it falls back to read-only. `volume.c:1307`, `ntfs-3g_common.c:448`
- A restart page of version 2.0 is refused (EPERM) even with `recover`; the FUSE driver then mounts read-only (`NTFS_MNT_MAY_RDONLY`, unless `remove_hiberfile`). `volume.c:685 ntfs_volume_check_logfile`, `ntfs-3g.c:4134 ntfs_open`
- Unmount writes nothing to `$LogFile`. `volume.c:173 __ntfs_volume_release`
- `ntfsfix` and `ntfsresize` also empty the log (`ntfsfix.c:330 empty_journal`, `ntfsresize.c:3038`). `ntfsrecover` is a replayer, not traced here.
- Consequence for builds: none of these write a log that needs replay. NTFS-VAL-LOG-001, NTFS-VAL-LOG-002, NTFS-VAL-LOG-004, NTFS-VAL-LOG-005, a removed case (volume not dismounted cleanly whose restart ...) need a Windows-written dirty volume or a byte-edit base. NTFS-VAL-LOG-003 (clean log with records) also needs Windows, since ntfs-3g leaves only 0xFF or the untouched log. The mount of an ntfs-3g build leaves mkntfs's 0xFF log unchanged.

## names: create, link, name spaces [NTFS-VAL-NAME-002, NTFS-VAL-NAME-004, NTFS-VAL-NAME-005, NTFS-VAL-NAME-006, NTFS-VAL-NAME-007, NTFS-VAL-NAME-008, NTFS-VAL-NAME-010; NTFS-GRD-NAME-018]

- A created name is namespace 0 (POSIX) with one `$FILE_NAME`, link count 1; a hard link adds another POSIX name and increments the count. `libntfs-3g/dir.c:1473 __ntfs_create`, `dir.c:2204 ntfs_link_i`, `dir.c:2285 ntfs_link`
- Only mkntfs system files are namespace 3 (`mkntfs.md`). Namespace 3 for a user file needs a collapsible DOS name set (next heading); namespace 1 comes with a DOS name.
- Folder bit: `$FILE_NAME` attributes of a folder carry 0x10000000 (`FILE_ATTR_I30_INDEX_PRESENT`), sizes 0; record flag 0x0002 is set. `dir.c:1473`
- Case: the FUSE driver `ntfs-3g` is case sensitive, so names differing only in case can be created. `ignore_case` is refused by `ntfs-3g` and accepted only by `lowntfs-3g`. `src/ntfs-3g_common.c:429`
- Forbidden Win32 names (trailing dot or space, `CON`, `NUL`, `COM1`…, `"*:<>?|\`) are accepted by default and refused with `windows_names`. `libntfs-3g/unistr.c:1502 ntfs_forbidden_chars`, `:1546 ntfs_forbidden_names`, `ntfs-3g.c:2150`
- Unpaired surrogates: `ALLOW_BROKEN_UNICODE` is 1, so a lone surrogate given in its 3-byte UTF-8 form is stored as one unit. `unistr.c:66`, `unistr.c:1032 ntfs_mbstoucs` (end-to-end through FUSE and the kernel: `unobserved`)
- 255 units: the name length is a u8 passed to create. The limit check is in `ntfs_mbstoucs`/FUSE; the longest accepted is `unobserved` here.
- Delete removes the name's index entry, decrements the link count, and at 0 removes reparse and object-id index entries and frees the records. `dir.c:1908 ntfs_delete`
- A `.`/`..` or `/`-containing name cannot be made through a path; NUL, `.`, `..` need a byte edit (NTFS-GRD-NAME-018). `unobserved` beyond that.

## names: DOS (8.3) names [NTFS-VAL-NAME-001, NTFS-VAL-NAME-002, NTFS-VAL-NAME-003]

- `setfattr -n system.ntfs_dos_name -v NAME <file>`; removal with `setfattr -x`. Set value is cut to 12 units; it must pass `ntfs_forbidden_names(strict)`, and the existing long name must pass the non-strict test. `libntfs-3g/dir.c:2684 ntfs_set_ntfs_dos_name`
- Short and long names that collapse (same upcased chars): one entry, namespace 3, no second name. `dir.c:2583 set_dos_name`
- Otherwise: a DOS (2) name is added, the old name deleted and the long name re-linked as Win32 (1): two entries for one record, link count 2. same function
- The DOS name is stored as given; reading the xattr returns it upcased. `dir.c:2460 ntfs_get_ntfs_dos_name`. It need not derive from the long name (NTFS-VAL-NAME-003).

## names: folder index and $UpCase [an unknown case, NTFS-VAL-INDEX-001, NTFS-VAL-INDEX-002, NTFS-VAL-INDEX-003, NTFS-VAL-INDEX-004, NTFS-VAL-INDEX-005, NTFS-VAL-INDEX-006, NTFS-VAL-INDEX-007; NTFS-VAL-NAME-009; NTFS-VAL-NAME-012; NTFS-GRD-INDEX-010..NTFS-INV-IDX-007; NTFS-GRD-NAME-013; NTFS-GRD-NAME-015]

- A new folder gets a resident `$INDEX_ROOT` with one end entry, collation 1, attribute type 0x30, index block size the volume's, clusters-per-block in clusters or in 512-byte units when the cluster is larger. `dir.c:1473 __ntfs_create`
- Growth: the root is moved to `$INDEX_ALLOCATION` with a `$BITMAP` (at least 8 bytes), then blocks split, giving deeper trees. Create many files. `libntfs-3g/index.c:1291 ntfs_ir_reparent`, `:1594 ntfs_ib_split`
- Deletes: an emptied leaf's bitmap bit is cleared and the block is not wiped or cut off (the code only clears the bit), so NTFS-VAL-INDEX-004 is reachable by deleting. Old bytes after the used size (NTFS-VAL-INDEX-005) come from entry removal: whether they are zeroed is `unobserved`. `index.c:1822 ntfs_index_rm_leaf`, `:1086 ntfs_ibm_clear`
- Index block 4096 whatever the cluster (see `boot: cluster…`), so `-c 512` gives NTFS-VAL-INDEX-003 and `-c 8192` or more gives NTFS-VAL-INDEX-002.
- NTFS-VAL-INDEX-006: the fixup stride is 512 (`mkntfs.md` `mkntfs:-s`); name lengths that put a byte across 0x1FE need a crafted set of names (not controllable from the code; verify by dump).
- The root's `.` entry comes from mkntfs (`mkntfs.md` `base: records…`), NTFS-VAL-NAME-009.
- `$UpCase` is read from the volume and used for collation and matching. `unistr.c:165 ntfs_names_full_collate`. mkntfs writes a 65536-entry table (`mkntfs.md` `what it writes`); a different table needs a byte edit (and `$UpCase:$Info`).
- NTFS-VAL-INDEX-007 (view index): `$Secure:$SII/$SDH` come from mkntfs; ntfs-3g adds `$Reparse:$R` and `$ObjId:$O` entries whose first 8 bytes are data offset and data length (`libntfs-3g/reparse.c:961 set_reparse_index`, `object_id.c:155 set_object_id_index`).
- INV-IDX and NTFS-GRD-NAME-013 are byte edits of a built folder.

## names: $STANDARD_INFORMATION size, security id of a new file [NTFS-VAL-INFO-001, NTFS-VAL-SECURITY-002, a removed case (file with both a non-zero security ...)]

- Default `ntfs-3g` mount (no user mapping): new files get securid 0, so a **48-byte** `$STANDARD_INFORMATION` and their own `$SECURITY_DESCRIPTOR` (everyone full access, owner and group Administrators, self-relative, DACL present). `src/ntfs-3g.c:2197`, `dir.c:1473`, `security.c:3433 ntfs_sd_add_everyone`
- With a mapping and a securid: **72-byte** `$STANDARD_INFORMATION` (owner id, quota, USN zero), no `$SECURITY_DESCRIPTOR`. `dir.c:1473`
- `ntfscp` always creates with securid 0, so the 48-byte form on a 3.1 volume. `ntfsprogs/ntfscp.c:823`
- A 48-byte record is upgraded to 72 bytes and the attribute removed only for records from 64 on, on 3.x, when permissions code upgrades it (option `addsecurids`, or ownership/mode changes with a mapping). `security.c:1083 upgrade_secur_desc`
- a removed case (file with both a non-zero security ...) (securid and leftover attribute together) is not produced: upgrade removes the attribute. Byte edit or an older writer; `unobserved`.
- A 1.2 volume cannot be made by mkntfs (writes 3.1), so NTFS-VAL-INFO-001's 1.2 case needs another writer.

## security: mapping, permissions, acl, $Secure [NTFS-VAL-SECURITY-001, NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-004, NTFS-VAL-SECURITY-005, NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007; NTFS-INV-SEC-001, NTFS-INV-SEC-002, NTFS-GRD-SECURITY-008]

- A mapping exists with `-o usermapping=<file>` or a mapping file, or when `-o permissions` or `-o acl` builds a default one (not when `inherit`, `uid=`, `gid=`, `umask=` are given). `ntfs-3g.c` near 4640 `ntfs_build_mapping` call, `ntfs-3g_common.c:389`, `:393`, `security.c:4406 ntfs_build_mapping`
- `acl` exists only in a build with POSIXACLS. `ntfs-3g_common.c:393`
- With a mapping, the securid comes from `ntfs_alloc_securid` (descriptor built from uid, gid, mode and parent ACL) or `inherit` (`ntfs_inherited_id`). `ntfs-3g.c:2197`, `security.c:2707`
- Descriptor entry: identical descriptors are shared (hash, size and bytes compared through `$SDH`); a new one gets the next id after the last `$SII` key and is appended to `$SDS`, written twice 0x40000 apart; a new 256 KiB block is first filled with zeros. `security.c:823 setsecurityattr`, `:624 entersecurityattr`, `:441 entersecurity_stuff`, `:481 entersecurity_data`
- NTFS-VAL-SECURITY-003: many distinct modes or ACLs until `$SDS` passes 0x40000; NTFS-VAL-SECURITY-004: enough ids that `$SII`/`$SDH` leave the root (view index growth uses the same index code).
- Raw descriptor: `setfattr -n system.ntfs_acl -v <hex>`. It must pass `ntfs_valid_descr`: revision 1; owner and group present and 4-aligned; DACL or SACL offset 0 allowed; an ACL needs its `*_PRESENT` control bit and revision 2 or 4; parts may not overlap. `libntfs-3g/acls.c:717`, `security.c:3260 ntfs_set_ntfs_acl`. So any part order (NTFS-VAL-SECURITY-005) and no or empty DACL (NTFS-VAL-SECURITY-006) can be written.
- ACE checks: types 0 and 1 need size = SID + 8; audit, callback, label, attribute and scoped types allow extra data; other types (object ACEs) are checked only for fitting in the ACL. `acls.c` near 560-600. So NTFS-VAL-SECURITY-007 is writable.
- Without the `$Secure` index (v1.x volume) it rewrites `$SECURITY_DESCRIPTOR` instead. `security.c:957 update_secur_descr`
- INV-SEC cases are byte edits of `$Secure` (mkntfs ids 0x100, 0x101 exist on a fresh volume, `mkntfs.md`).

## meta: times and file attributes [NTFS-VAL-INFO-002, NTFS-VAL-INFO-003, NTFS-VAL-INFO-004, NTFS-VAL-INFO-005]

- `system.ntfs_times` value: up to 4 little-endian u64 FILETIMEs: creation, modification, access; the fourth is ignored and the change time is set to now. Needs at least 8 bytes; `XATTR_CREATE` refused. `system.ntfs_times_be` is the big-endian form; `system.ntfs_crtime[_be]` sets creation only. No range check, so 0, pre-1970, post-2106 and top-bit values go in (NTFS-VAL-INFO-003). `libntfs-3g/inode.c:1529 ntfs_inode_set_times`, `xattrs.c:704`
- Set times go to `$STANDARD_INFORMATION` and every `$FILE_NAME` in the record. `inode.c:1529`. Index entries are refreshed from the inode on close (`inode.c:799 ntfs_inode_sync_file_name`); the inode keeps the same values.
- NTFS-VAL-INFO-004 (newer in `$STANDARD_INFORMATION` than in the folder entry): every ntfs-3g path syncs names; a stale copy is what Windows leaves. Use a byte edit of the index entry, or `unobserved`.
- `system.ntfs_attrib` settable bits: read-only, hidden, system, archive, temporary, offline, not-content-indexed (plus compressed on folders). `security.c:77 FILE_ATTR_SETTABLE`, `:4519 ntfs_set_ntfs_attrib`
- `hide_dot_files` sets HIDDEN on new dot names. `dir.c:1473`, `ntfs-3g_common.c:424`
- Access time default is `relatime`. `ntfs-3g.c:4129`

## meta: reparse points and symlinks [NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002, a removed case (junction or symbolic link that points ...), NTFS-VAL-REPARSE-003, NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-008, NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-006, NTFS-VAL-REPARSE-007; NTFS-GRD-REPARSE-009, NTFS-INV-REP-002]

- `setfattr -n system.ntfs_reparse_data -v <hex of the whole REPARSE_DATA_BUFFER>`: header (tag, data length, reserved), GUID for non-Microsoft tags, data. Checks: tag not 0; total = length + 8 (24 third-party). `libntfs-3g/reparse.c:484 valid_reparse_data`, `:1217 ntfs_set_ntfs_reparse_data`
- Extra checks only: mount point (0xA0000003) needs a folder and substitute name inside the buffer; symlink name inside the buffer; LX symlink version 2; AF_UNIX/FIFO/CHR/BLK need empty data and the recall-on-open flag. Any other tag (cloud 0x9000001A.., third-party) is accepted with length only (NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-007). `reparse.c:484`
- Effects: adds `$REPARSE_POINT`, sets attribute flag 0x400, adds an `$Extend\$Reparse:$R` entry (tag, file reference). 3.x only. Works on non-empty folders: no emptiness check seen (NTFS-VAL-REPARSE-006). Large data becomes non-resident through normal attribute writes (NTFS-VAL-REPARSE-003; upper bound `unobserved`). `reparse.c:961 set_reparse_index`, `:1086 update_reparse_data`
- Junction, relative or absolute symlink, and self-pointing links (NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002, a removed case (junction or symbolic link that points ...)) are all written this way; ntfs-3g has no command that creates a junction or an `0xA000000C` link by itself.
- `ln -s` under the default `special_files=interix` writes **no reparse point**: a file with the SYSTEM attribute whose `$DATA` is `IntxLNK\x01` plus the UTF-16 target. `dir.c:1473`, `include/ntfs-3g/volume.h:102`
- `-o special_files=wsl`: `ln -s` writes `IO_REPARSE_TAG_LX_SYMLINK` (version 2 then UTF-8 target, NTFS-VAL-REPARSE-004) on an empty `$DATA`; fifo, socket, char and block nodes write the empty reparse data with recall-on-open and `$EA` `$LXMOD` (and `$LXDEV` major/minor for devices) (NTFS-VAL-REPARSE-008). `dir.c:1473`, `reparse.c:1365`, `:1404`, `libntfs-3g/ea.c:541 ntfs_ea_set_wsl_not_symlink`
- INV-REP cases are byte edits: the setter refuses inconsistent lengths.

## meta: extended attributes [NTFS-VAL-EA-001, an unknown case; NTFS-VAL-EA-004]

- `setfattr -n system.ntfs_ea -v <hex of FILE_FULL_EA_INFORMATION list>` writes the list unchanged as `$EA` and computes `$EA_INFORMATION` (packed length, need-EA count, unpacked length). Sets the whole list at once. 3.x only. `libntfs-3g/ea.c:316 ntfs_set_ntfs_ea`
- Each entry: next offset non-zero (also on the last entry), 4-aligned, inside the buffer, name non-empty and NUL-terminated, padding 0..3; names are not validated. `ea.c:229 ntfs_ea_inconsistent`
- No size limit is checked; `ea_length` is stored in 16 bits. Large values make `$EA` non-resident (an unknown case). `ea.c:159 ntfs_update_ea`
- `user.*` xattrs are named `$DATA` streams under the default `streams_interface=xattr`, not EAs (`mkntfs.md` `ntfs-3g: named streams`). `ntfs-3g.c:4129`
- NTFS-VAL-EA-004 is a byte edit (the setter refuses bad lists).

## meta: object ids [NTFS-VAL-ATTR-005]

- `setfattr -n system.ntfs_object_id -v <16 or 64 bytes>`. `$OBJECT_ID` gets only the 16-byte id; all 64 bytes (birth volume, birth object, domain) go to the `$Extend\$ObjId:$O` entry. So the 64-byte **attribute** form is not written by ntfs-3g. `libntfs-3g/object_id.c:543 ntfs_set_ntfs_object_id`, `:347 update_object_id`, `:155 set_object_id_index`
- A GUID already indexed for another file is refused (EEXIST). Under 16 bytes refused.
- `mkntfs -U` gives `$Volume` a 16-byte one (`mkntfs.md` `mkntfs:-U`).

## meta: EFS [NTFS-VAL-DATA-012]

- With `-o efs_raw`, `system.ntfs_efsinfo` adds the `$LOGGED_UTILITY_STREAM` (`$EFS`), sets ENCRYPTED in the file attributes and the encrypted flag 0x4000 on the streams; the data must be given already padded and encrypted. Compressed or already encrypted files are restricted. `libntfs-3g/efs.c:209 ntfs_set_efs_info`, `:131 fixup_loop`
- Exact requirements on the raw data stream are `unobserved` here; real ciphertext comes from Windows.

## meta: invariants on $STANDARD_INFORMATION [NTFS-GRD-INFO-006, NTFS-INV-INFO-002; NTFS-INV-REP-002]

- ntfs-3g writes 48 or 72 bytes only, and every record it creates has the attribute. Short, missing, or a flag/attribute mismatch needs a byte edit of a built file record (bases in `mkntfs.md`). `dir.c:1473`
