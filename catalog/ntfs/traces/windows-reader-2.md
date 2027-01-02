# Reader trace: windows-reader and chkdsk, areas boot, dir, meta, log (NTFS)

Readers: `windows-reader` and `chkdsk` (rules.md section 3), closed. Only Microsoft documents give an outcome for them. Areas data and record: `traces/windows-reader.md`.

- `documented`: a Microsoft document says it. `unobserved`: no document among the sources says it; Phase 2 observes it.
- `witness` (code): what linux v7.3 `fs/ntfs3` or ntfs-3g 2026.12.17 does. It names what a plausible reader does and is never the expected answer.
- MS-FSA says nothing about damaged on-disk structures, and it is an abstract object model. So **every `NTFS-INV-*` stub is `unobserved` for windows-reader and chkdsk** unless a line says otherwise (see `windows-reader.md`, head).
- Pointer prefixes: `web:` = `.corpus-work/ntfs/web/`; `ntfs3:` = `linux:fs/ntfs3/`; `ntfs-3g:` paths are under the ntfs-3g source root.
- chkdsk exit codes and reports: `unobserved` for every stub here (`windows-reader.md`, "chkdsk verdict"). The cached `windowsserverdocs` commands folder has no chkdsk, chkntfs or fsutil page.

## check: boot sector geometry, cluster and record size coding [an unknown case, NTFS-VAL-BOOT-001, NTFS-VAL-BOOT-002, NTFS-VAL-BOOT-003, an unknown case, NTFS-VAL-BOOT-004]

- documented: the boot sector's BPB and the NTFS fields locate `$MFT` and `$MFTMirr`; format gives 16 sectors to boot sector and bootstrap (`web:ntfs-how-works.txt:181-183`, `:522`). A non-zero "reserved sectors" makes NTFS fail the mount (`:264`; no stub).
- The sectors-per-cluster encodings (an unknown case, NTFS-VAL-BOOT-001), 4096-byte sectors (NTFS-VAL-BOOT-002), the signed and positive record/index size bytes (NTFS-VAL-BOOT-003, an unknown case) and a total-sector count short of the partition (NTFS-VAL-BOOT-004): no reader rule found: `unobserved`; a volume Windows formatted must read.
- Witness: ntfs-3g accepts plain 1..128 and 240..253 as 2^(256-n) (`ntfs-3g:libntfs-3g/bootsect.c:84-105`) and record size bytes as clusters or a shift (`:134-154`). ntfs3: `true_sectors_per_clst` (`ntfs3:super.c:970`); record size positive = clusters, negative = 2^-n bytes (`:1080-1086`).

## check: boot sector damage and the copy [NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-006, NTFS-INV-BOOT-004, NTFS-DMG-BOOT-007]

- documented: NT 3.5x keeps the copy in the middle of the volume, NT 4.0 and Windows 2000 at the end (`web:kb-q153973.txt:41`; `web:kb-q121517.txt:44`). Both articles restore it by hand with a disk editor.
- Whether current Windows mounts from the copy when sector 0 is zeroed or bad (NTFS-DMG-BOOT-007): `unobserved`. Outcomes for NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-006, NTFS-INV-BOOT-004: `unobserved`.
- Witness (NTFS-DMG-BOOT-007): ntfs3 tries the last sector of the device when the first sector is invalid and reports "Alternative boot" (`ntfs3:super.c:1254-1277`). Witness (NTFS-INV-BOOT-004): ntfs3 compares the device size with the volume size (`:1176`).

## check: volume information, version and flags [NTFS-VAL-VOLUME-004, NTFS-INV-VOL-001]

- documented: `$Volume` holds the serial number, creation time and dirty flag (`ms-fscc:ms-fscc.txt:4418`). `FSCTL_GET_NTFS_VOLUME_DATA` extended data reports the NTFS and LFS major and minor versions (`sdk-api:sdk-api-src/content/winioctl/ns-winioctl-ntfs_extended_volume_data.md:61-69`). Volumes below 3.0 fail object id and reparse FSCTLs with `STATUS_VOLUME_NOT_UPGRADED` (`ms-fsa:ms-fsa.txt:2838-2901`).
- What a mount does with dirty 0x0001, upgrade 0x0004, 0x0008 or 0x8000, and whether a read-only attach keeps them: `unobserved`.
- Witness: ntfs3 refuses a read-write mount of a dirty volume without `force` (`ntfs3:super.c:1451-1453`); read-only mounts.
- NTFS-INV-VOL-001 (missing or short `$VOLUME_INFORMATION`): `unobserved`.

## check: volume label [NTFS-VAL-VOLUME-001, NTFS-VAL-VOLUME-002, NTFS-VAL-VOLUME-003, NTFS-GRD-VOLUME-006]

- documented: the label Win32 sets is at most 32 characters (`sdk-api:sdk-api-src/content/winbase/nf-winbase-setvolumelabelw.md:91`); an empty label is supported (`ms-fsa:ms-fsa.txt:396`). The same line calls it a "16-character Unicode string", which disagrees with 32.
- NTFS-VAL-VOLUME-002 (33..128 characters): what Windows returns (whole, cut or error): `unobserved`. Witness: ntfs-3g allows up to 0x100 bytes (`ntfs-3g:libntfs-3g/volume.c:1943`).
- NTFS-VAL-VOLUME-003 (no attribute or length 0): `unobserved` as a form; an empty label is the expected model.
- NTFS-GRD-VOLUME-006 (non-resident, odd or over-long): `unobserved`.

## check: folder index layout [an unknown case, NTFS-VAL-INDEX-001, NTFS-VAL-INDEX-002, NTFS-VAL-INDEX-003, NTFS-VAL-INDEX-004, NTFS-VAL-INDEX-005, NTFS-VAL-INDEX-006, NTFS-VAL-INDEX-007]

- documented: folder enumeration order is not guaranteed; NTFS usually returns names alphabetically (`sdk-api:sdk-api-src/content/fileapi/nf-fileapi-findnextfilew.md:103-115`).
- Index trees, block/cluster size ratios, free blocks with old entries, slack after the end entry and fixups: no document: `unobserved`; a volume Windows wrote must list exactly its live names. View indexes (NTFS-VAL-INDEX-007) have no user-visible listing: `unobserved`.
- The multi-sector fixup method is documented (`windows-reader.md`, "update sequence array"), which bears on NTFS-VAL-INDEX-006.
- Witness: not traced for the tree walk.

## check: folder index damage [NTFS-GRD-INDEX-010, NTFS-GRD-INDEX-011, NTFS-GRD-INDEX-012, NTFS-DMG-INDEX-013, NTFS-DMG-INDEX-014, NTFS-GRD-INDEX-015, NTFS-INV-IDX-007]

- windows-reader and chkdsk: `unobserved` for all seven.
- Witness: not traced.

## check: folder tree loops and bad names [NTFS-GRD-NAME-013, NTFS-GRD-NAME-018]

- What Windows does with a folder entry that refers to an ancestor, or an illegal stored name: `unobserved`. Witness: not traced. A junction to an ancestor is a valid form (a removed case (junction or symbolic link that points ...)), not this damage.

## check: name spaces, short names and DOS aliases [NTFS-VAL-NAME-001, NTFS-VAL-NAME-002, NTFS-VAL-NAME-003]

- documented: an open matches a link's name or its short name (`ms-fsa:ms-fsa.txt:1491,1501`). A short name is optional and 8.3 (`ms-fscc:ms-fscc.txt:366,737`; `ms-fsa:ms-fsa.txt:486`), and can be set to any 8.3 name (`ms-fscc:ms-fscc.txt:3922`), so it need not derive from the long one.
- Name-space byte values and which entries a listing returns: `unobserved` as document claims. A listing shows one entry per name; the short name comes as a field of it (`ms-fscc:ms-fscc.txt:2752`).
- Witness: ntfs3 and ntfs-3g leave DOS-only entries out of listings (`ntfs3:dir.c:343`, `ntfs-3g:src/ntfs-3g.c:1280`).

## check: case collisions and per-folder case sensitivity [NTFS-VAL-NAME-004]

- documented: an open is case-insensitive or case-sensitive as a property of the open (`ms-fsa:ms-fsa.txt:1412,1479`). Win32 programs are told not to assume case sensitivity (`win32:desktop-src/FileIO/naming-a-file.md:32`).
- The per-folder case-sensitive flag, how it is stored and what a listing or default open does with two names differing only in case: no document among the sources: `unobserved`.
- Witness: ntfs3 compares case-insensitively first, then case-sensitively (`ntfs3:index.c:50-63`). ntfs-3g picks by a volume mount option (`ntfs-3g:libntfs-3g/dir.c:287,335`).

## check: unusual names [NTFS-VAL-NAME-005, NTFS-VAL-NAME-006, NTFS-VAL-NAME-007]

- documented: Win32 reserves `< > : " / \ | ? *`, device names such as CON, and a trailing space or period, although "the underlying file system may support such names" (`win32:desktop-src/FileIO/naming-a-file.md:36-60`). So NTFS-VAL-NAME-005 is stored legally; what a Win32 listing returns and how it is opened: `unobserved`.
- NTFS-VAL-NAME-006 (unpaired surrogate), NTFS-VAL-NAME-007 (255 units): no special rule: `unobserved`.

## check: hard links [NTFS-VAL-NAME-008]

- documented: hard links are files only, on one volume (`win32:desktop-src/FileIO/hard-links-and-junctions.md:16,26`). `NumberOfLinks` counts the links (`ms-fsa:ms-fsa.txt:4867`). Data and attributes are shared, but the size and attribute information in a directory entry is visibly updated only at the link the change went through (`hard-links-and-junctions.md:18`). So two entries of one file may list different sizes.
- Whether short-name entries count in `NumberOfLinks`: `unobserved`.

## check: the root's "." entry, folder detection [NTFS-VAL-NAME-009, NTFS-VAL-NAME-010]

- documented: none about the on-disk root entry or the flag 0x10000000 against 0x10. The record flag 0x0002 is documented as "file name index present" (`windows-reader.md`, "in-use flag").
- Whether Windows returns "." for the root and which field decides "folder": `unobserved`. Witness: not traced for ".".

## check: $UpCase [NTFS-VAL-NAME-012, NTFS-GRD-NAME-015]

- No Microsoft document among the sources names the table or says a reader uses the volume's copy: `unobserved`, for both the valid case and the damaged table.
- Witness: ntfs3 and ntfs-3g compare names through the volume's table (`ntfs3:index.c:62-63`, `ntfs-3g:libntfs-3g/dir.c:335-338`).

## check: $STANDARD_INFORMATION versus the name copy, forms and times [NTFS-VAL-INFO-001, NTFS-VAL-INFO-002, NTFS-VAL-INFO-003, NTFS-VAL-INFO-004, NTFS-VAL-INFO-005]

- documented: a link (the directory entry) holds a duplicate of the file's times and sizes, updated by a separate algorithm (`ms-fsa:ms-fsa.txt:483`, `:1375-1385`). Last-access updates are optional (`:463`). Attributes from a listing may not be current on NTFS; `GetFileInformationByHandle` gives current ones (`sdk-api:sdk-api-src/content/fileapi/nf-fileapi-findfirstfilew.md:135-137`).
- So NTFS-VAL-INFO-004: an open handle reports the file's values; what a listing reports from a stale index is the index copy by this model, not observed here: `unobserved`.
- NTFS-VAL-INFO-001 (48-byte form), NTFS-VAL-INFO-003 (out-of-range times): `unobserved`. NTFS-VAL-INFO-002: times are FILETIME (`ms-fsa:ms-fsa.txt:461-463`); sub-second and creation-after-modification need no rule. NTFS-VAL-INFO-005: attribute flag values are in `ms-fscc:ms-fscc.txt` section 2.6; the stored 0x10000000 is not: `unobserved`.
- Witness: ntfs3 takes times from `$STANDARD_INFORMATION` (`ntfs3:inode.c:188-194`), as does ntfs-3g (`ntfs-3g:libntfs-3g/inode.c:203`).

## check: standard information damage [NTFS-GRD-INFO-006, NTFS-INV-INFO-002]

- windows-reader and chkdsk: `unobserved`. Witness: not traced.

## check: security descriptors, $Secure and per-file [NTFS-VAL-SECURITY-001, NTFS-VAL-SECURITY-002, a removed case (file with both a non-zero security ...), NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-004, NTFS-VAL-SECURITY-005, NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007]

- documented: a descriptor is the MS-DTYP form (`ms-fsa:ms-fsa.txt:458`; `ms-dtyp` sections 2.4.4-2.4.6). It is queried per requested part (`ms-fsa:ms-fsa.txt:5144-5190`). How the file system stores it is opaque to the object model (`:6697`).
- So NTFS-VAL-SECURITY-005, NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007: self-relative form with offsets, a null DACL (present with offset 0), an empty DACL and the ACE layouts are defined by MS-DTYP and must come back with the same meaning. Whether Windows rewrites order on query: `unobserved`.
- NTFS-VAL-SECURITY-001..NTFS-VAL-SECURITY-004 (`$Secure` lookup, mirrored `$SDS` blocks, index depth, per-file attribute, both present): `unobserved`, including which one wins in a removed case (file with both a non-zero security ...).
- Witness: ntfs3 finds an id in `$SII` (`ntfs3:fsntfs.c:1989-2021`); which of the two ntfs-3g prefers was not traced.

## check: security damage [NTFS-INV-SEC-001, NTFS-INV-SEC-002, NTFS-GRD-SECURITY-008]

- windows-reader and chkdsk: `unobserved` for all three. Witness: not traced.

## check: reparse tags and what a listing shows [NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002, NTFS-VAL-REPARSE-003, NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-008, NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-006, NTFS-VAL-REPARSE-007]

- documented: a listing flags `FILE_ATTRIBUTE_REPARSE_POINT` and gives the tag (`win32:desktop-src/FileIO/reparse-point-tags.md:15`; `EaSize` holds it in some classes, `ms-fscc:ms-fscc.txt:2788`). Listing a symbolic link describes the link, not the target (`win32:desktop-src/FileIO/symbolic-link-effects-on-file-systems-functions.md:94-108`). `GetCompressedFileSize` follows it (`:112-114`).
- documented: tag bits M, R, N (name surrogate), D (folder may have children; never with N) (`ms-fscc:ms-fscc.txt:494-499`). All Microsoft tags except SYMLINK are server side (`:502`). Tags: mount point, symlink (`:507,516`), cloud (`:528-543`), LX symlink, AF_UNIX, FIFO, CHR, BLK (`:546-556`).
- documented: an open without `FILE_OPEN_REPARSE_POINT` of a tagged file fails with `STATUS_REPARSE` for a filter (`ms-fsa:ms-fsa.txt:1680`). `FSCTL_GET_REPARSE_POINT` returns the tag, length, data and, for non-Microsoft tags, the GUID (`:3320-3345`).
- So NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002: a listing shows the link and its target data is readable through the handle. NTFS-VAL-REPARSE-006: D set means the folder's children exist and are listed. NTFS-VAL-REPARSE-003: a non-resident value: no rule, `unobserved`. NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-008, NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-007: content through a normal open without the owning filter is `unobserved`; the model is `STATUS_REPARSE` with no handler.
- Witness: ntfs3 treats mount point, symlink and any other name-surrogate tag as a symlink (so LX symlink too), WOF specially, dedup marked, other tags as ordinary files (`ntfs3:frecord.c:1826-1893`, `ntfs3:inode.c:347-372`). ntfs-3g translates mount point, symlink and LX forms (`ntfs-3g:libntfs-3g/reparse.c:503-545`), reports other tags as "unsupported reparse tag" (`ntfs-3g:src/ntfs-3g.c:217`).

## check: link loops [a removed case (junction or symbolic link that points ...)]

- documented: junctions link folders through reparse points (`hard-links-and-junctions.md:38`). The walk rules.md section 3 never passes through a reparse folder, so a loop is not followed.
- How Windows ends a followed loop: `unobserved`.

## check: reparse damage [NTFS-GRD-REPARSE-009, NTFS-INV-REP-002]

- windows-reader and chkdsk: `unobserved` (the 16 KiB and length rules of `ms-fscc` 2.1.2 describe valid buffers, not what a reader does with bad ones). Witness: ntfs-3g checks the data length against the value size (`ntfs-3g:libntfs-3g/reparse.c:496-500`).

## check: extended attributes [NTFS-VAL-EA-001, an unknown case, NTFS-VAL-EA-004]

- documented: a query returns as many whole `FILE_FULL_EA_INFORMATION` entries as fit, `STATUS_NO_EAS_ON_FILE` if none; it needs `FILE_READ_EA` (`ms-fsa:ms-fsa.txt:4745-4758`). `EaSize` in listings is the combined EA length (`ms-fscc:ms-fscc.txt:2898`).
- Non-resident `$EA` (an unknown case) and the on-disk padding: no rule: `unobserved`. NTFS-VAL-EA-004: `unobserved`.
- Witness: not traced.

## check: object ids [NTFS-VAL-ATTR-005]

- documented: a file may carry an object id (16 bytes plus birth ids in `FILE_OBJECTID_INFORMATION`), from 3.0 on (`ms-fsa:ms-fsa.txt:450,466`, `:3309`; `win32:desktop-src/FileIO/distributed-link-tracking-and-object-identifiers.md:54`). `FSCTL_GET_OBJECT_ID` is in `ms-fsa` 2.1.5.10.13.
- Whether Windows pads or accepts the 16-byte on-disk value: `unobserved` (rules.md section 7 erratum).

## check: EFS file without a key [NTFS-VAL-DATA-012]

- documented: `FILE_ATTRIBUTE_ENCRYPTED` marks a file whose data streams are all encrypted (`ms-fscc:ms-fscc.txt:4285`); Windows sets it in the duplicate information and creates `$EFS` (`:4651`). Sparse files can be encrypted (`win32:desktop-src/FileIO/file-encryption.md:26`).
- What a listing shows and what an open or read returns on a machine without the key: not stated: `unobserved`. rules.md section 7 (listed, read errors) is the project's answer, not a document.
- Witness: ntfs-3g shows ciphertext only with the `efs_raw` option (`ntfs-3g:src/ntfs-3g.c:929`); ntfs3 sets the encrypted flag (`ntfs3:inode.c:258`), its read was not traced.

## check: replay on mount [NTFS-VAL-LOG-001, NTFS-VAL-LOG-002, NTFS-VAL-LOG-005, a removed case (volume not dismounted cleanly whose restart ...)]

- documented: NTFS writes the log records before the metadata, and after a failure redoes committed transactions and undoes incomplete ones (`web:ntfs-how-works.txt:834-847`, `:859-861`). This gives SI-129's one view after replay for NTFS-VAL-LOG-001 and NTFS-VAL-LOG-002; user data is guaranteed only if flushed (`:847`).
- Wrapped log, tail-page copies, torn last page, client restart version 0 tables: no document: `unobserved`.
- Witness: ntfs3 replays at mount (`ntfs3:fsntfs.c:325-340`). ntfs-3g does not replay: it refuses or falls back to read-only, and with the recover flag empties the log (`ntfs-3g:libntfs-3g/volume.c:1307-1318`).

## check: clean or reset log [NTFS-VAL-LOG-003]

- documented: nothing about the clean flag, an all-0xFF log or CHKD pages: `unobserved`.
- Witness: ntfs-3g treats a log with no client in use, or with `RESTART_VOLUME_IS_CLEAN`, as clean (`ntfs-3g:libntfs-3g/logfile.c:696-715`); ntfs3 recognises the CHKD signature (`ntfs3:fslog.c:1277,1323`).

## check: log versions 1.1 and 2.0 [NTFS-VAL-LOG-004]

- documented: Windows 8 and later upgrade the log to 2.0 on mount and downgrade on clean dismount; a volume not cleanly dismounted keeps 2.0, which earlier Windows does not recognise. `NtfsDisableLfsUpgrade` keeps 1.1 (`web:lfs-wiki.txt`, `:37-39`; a saved copy of a Microsoft article as posted on a wiki page). The LFS version is reported by the volume data call (above).
- Replay of a dirty 2.0 log by a current build: `unobserved`.
- Witness: ntfs3 accepts major versions up to 2 (`ntfs3:fslog.c:445-448`); ntfs-3g accepts 1.1 and 2.0 restart pages (`ntfs-3g:libntfs-3g/logfile.c:93-100`).

## check: restart and log record damage [NTFS-INV-LOG-001, NTFS-GRD-LOG-007, NTFS-GRD-LOG-008]

- windows-reader and chkdsk: `unobserved`. Documented only: the two-phase log recovery above. Whether an unusable log refuses the mount or is reset: `unobserved`.
- Witness: ntfs-3g rejects bad restart pages (`ntfs-3g:libntfs-3g/logfile.c:57-100`); replay-record checks in ntfs3 were not traced.

## check: USN change journal (no stub)

- documented: a per-volume change journal records changes; old records may be discarded (`win32:desktop-src/FileIO/change-journals.md:13`, `change-journal-records.md:13`). That `$J` is a sparse stream is not stated by a document among the sources: `unobserved`; reading it as an ordinary sparse stream is covered in `windows-reader.md`, "sparse attribute". Whether Windows lets a program open `$Extend\$UsnJrnl`: `unobserved`.

## check: TxF leftovers (no stub)

- documented: TxF exists and Microsoft advises against it (`win32:desktop-src/FileIO/about-transactional-ntfs.md:11-13`). What a mount does with leftover `$TXF_DATA`, `$Extend\$RmMetadata` or TxF logs, and what a listing shows: `unobserved` (open transactions are out of scope, rules.md section 1).
