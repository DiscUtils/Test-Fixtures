# Trace: the closed reference writer, Windows Server 2025, part 2 (areas boot, dir, meta, log)

Part 1 is `traces/windows.md` (areas data and record). Nothing here was run or observed.

- `documented`: a Microsoft document says it, at the pointer. It says what Microsoft states, not what was seen on a volume.
- `unobserved`: no pinned Microsoft source says it. Phase 2 observes it.
- `web:` = `.corpus-work/ntfs/web/`. Old-release pages (NT, 2000, 2003) say nothing certain about Server 2025.
- Command pages for `format`, `label`, `fsutil`, `mklink`, `icacls`, `cacls` and `cipher` are not in the pinned sources. Their syntax is `unobserved`.
- `B:` = `tools/lab/src/LabFixtures.Ntfs/NtfsBuilder.cs`. "Lab" says what the generator asks Windows to do; the on-disk result is `unobserved`.
- Short source names: sdk = `sdk-api:sdk-api-src/content`, fileio = `win32:desktop-src/FileIO`, ddi = `windows-driver-docs-ddi:wdk-ddi-src/content/ntifs`, fsa = `ms-fsa:ms-fsa.txt`, fscc = `ms-fscc:ms-fscc.txt`.

## format /A: (cluster size) and /L, boot sector fields [an unknown case, NTFS-VAL-BOOT-001, NTFS-VAL-BOOT-003, an unknown case, NTFS-VAL-BOOT-004]

Cluster sizes, `/L` and defaults: see `windows.md`, "format /FS:NTFS /A:", "format /L" and "Defaults by volume size".

- an unknown case: any format up to 64 KB clusters. Lab: 512 to 65536 (B:45, B:869).
- NTFS-VAL-BOOT-001: `/A:128K` to `/A:2M` (`documented` to exist, windows.md). The encoding of the sectors-per-cluster byte is `unobserved`. Not in the lab.
- NTFS-VAL-BOOT-003: `documented` (Server 2003): a negative size byte means 2 to the absolute value; example record byte 0xF6 (web:ntfs-how-works.txt:362-368). A negative index byte comes from clusters above 4 KB.
- an unknown case: `documented` (Server 2003): a positive byte counts clusters (web:ntfs-how-works.txt:368, :378-384). Route: `/A:512` or `/A:1024` (records), 4 KB clusters (index 1). `/L` changes the record byte.
- NTFS-VAL-BOOT-004: any format; Total Sectors is at 0x28 in the BPB (web:ntfs-how-works.txt:344, `documented` as the total sectors). Where the volume ends relative to the partition is `unobserved`.

## 4096-byte sectors [NTFS-VAL-BOOT-002]

- Route: format a 4K-native virtual disk. The boot sector it gets is `unobserved`. Not in the lab (B:844 asks for 512-byte physical sectors on small clusters only).

## Volume label: format /V:, label, SetVolumeLabel [NTFS-VAL-VOLUME-001, NTFS-VAL-VOLUME-002, NTFS-VAL-VOLUME-003]

- `documented`: the longest label is 32 characters (sdk/winbase/nf-winbase-setvolumelabelw.md:91); a NULL name deletes the label (:78-80).
- `documented`, differing: the abstract volume model calls the label "a 16-character Unicode string", empty allowed (fsa:396).
- NTFS-VAL-VOLUME-001: `/V:`, `label` or `SetVolumeLabelW` with non-ASCII text. Surrogate pairs are `unobserved`. Lab gives the image name, ASCII (B:869).
- NTFS-VAL-VOLUME-002: Windows is documented to stop at 32; longer labels are asked of the ntfs-3g tools, not of this writer.
- NTFS-VAL-VOLUME-003: format without a label, or delete it. Whether the attribute is absent or empty is `unobserved`.

## Volume flags: dirty bit and others [NTFS-VAL-VOLUME-004]

- `unobserved`: no pinned page says when Server 2025 sets or clears `$VOLUME_INFORMATION` flags. Routes: a dirty-bit command (`fsutil dirty set`, syntax `unobserved`), chkdsk, then a clean dismount. The NT4 and upgrade bits have no known route on this release.

## Large folders and index blocks [an unknown case, NTFS-VAL-INDEX-001, NTFS-VAL-INDEX-002, NTFS-VAL-INDEX-003, NTFS-VAL-INDEX-004, NTFS-VAL-INDEX-005, NTFS-VAL-INDEX-006]

- All `unobserved` on disk. No pinned document describes the writer's splits, merges or remnants.
- an unknown case, NTFS-VAL-INDEX-001: many files with long names in one folder; Lab B:285-297 (3000 names), B:704-735.
- NTFS-VAL-INDEX-002: clusters of 8 KB or more with a large folder. NTFS-VAL-INDEX-003: clusters of 512 to 2048 bytes. Lab recipes `w2025-kitchen-64k`, `-512`.
- NTFS-VAL-INDEX-004, NTFS-VAL-INDEX-005: create many, delete many or all. Lab deletes every third name (B:293-296).
- NTFS-VAL-INDEX-006: occurs by chance in a large folder; placement cannot be chosen.

## View indexes: $Secure, $ObjId, $Reparse [NTFS-VAL-INDEX-007]

- `documented`: an index of all object IDs is stored on the volume (fileio/distributed-link-tracking-and-object-identifiers.md:19). `$Secure` holds the security descriptors (web:ntfs-how-works.txt:494-498, old release).
- Route: a format, then object IDs, reparse points and ACL changes (sections below). Entry layout `unobserved`.

## Short names: fsutil 8dot3name, file setshortname [NTFS-VAL-NAME-001, NTFS-VAL-NAME-003]

`SetFileShortNameW` and the per-volume default: see `windows.md`, "setshortname and fsutil 8dot3name".

- `documented`: an empty string removes the short name (sdk/winbase/nf-winbase-setfileshortnamew.md:69).
- `documented`: the generated name is implementation-specific and unique in the folder (fsa:1600-1604).
- `documented` (Server 2003): how long names are turned into 8.3 names (web:ntfs-how-works.txt:691-699).
- NTFS-VAL-NAME-001: turn 8.3 names on (Lab B:633), create long names (B:512-524). NTFS-VAL-NAME-003: an explicit alias not derived from the name (B:525-526, `EXPLCT.TXT`).

## Namespaces, case, unusual names [NTFS-VAL-NAME-002, NTFS-VAL-NAME-005, NTFS-VAL-NAME-006, NTFS-VAL-NAME-007, NTFS-VAL-NAME-009, NTFS-VAL-NAME-010]

- All namespace bytes are `unobserved`.
- NTFS-VAL-NAME-002: a name that already fits 8.3 (Lab B:516), or a volume with 8.3 names off. A POSIX-only name without a partner has no documented route.
- NTFS-VAL-NAME-005, NTFS-VAL-NAME-006: the Win32 API forbids or cannot be relied on to pass these; a route through the native API or the `\\?\` prefix is `unobserved`. Not in the lab.
- NTFS-VAL-NAME-007: a 255-character name. `documented` for Server 2003 (web:ntfs-how-works.txt:685). Not in the lab (longest there is below 50).
- NTFS-VAL-NAME-009: the root's "." entry is made by format. NTFS-VAL-NAME-010: any folder.

## fsutil file setCaseSensitiveInfo [NTFS-VAL-NAME-004]

- `documented`: a per-folder flag `FILE_CS_FLAG_CASE_SENSITIVE_DIR` 0x1 exists (ddi/ns-ntifs-_file_case_sensitive_information.md:56). The command syntax and the namespace of names made under it are `unobserved`.
- Lab: `setCaseSensitiveInfo ... enable`, then `Alpha.txt`, `ALPHA.txt`, `alpha.txt` and `Sub`/`sub` (B:529-545).

## File hard links [NTFS-VAL-NAME-008]

`CreateHardLinkW`, 1023-link limit: see `windows.md`, "File hard links".

- Route: links in one folder and in others. Lab B:337-342 (200 names), B:433-441.

## $UpCase [NTFS-VAL-NAME-012]

- Made by format. `unobserved`: the table's content and whether it differs between releases. Lab creates non-ASCII names (B:260, B:517).

## Times: SetFileTime [NTFS-VAL-INFO-002, NTFS-VAL-INFO-003]

- `documented`: times are 100 ns units since 1601 UTC (fscc:485). In `SetFileTime`, 0 means "leave unchanged" and 0xFFFFFFFF in both halves stops updates (sdk/fileapi/nf-fileapi-setfiletime.md:76-84).
- `documented`: a time below -2 passed to `FileBasicInformation` is refused, and 0, -1 and -2 have special meanings (fsa:5314-5317, :5354). So 1601 exactly and top-bit-set times are not settable this way; they are byte edits.
- NTFS-VAL-INFO-002: ordinary use and copying a file (copied files are `unobserved`); Lab back-dates one file (B:275-277).
- NTFS-VAL-INFO-003: values before 1970 or after 2038 and 2106 are positive FILETIMEs, so `SetFileTime` is the route; what Server 2025 stores is `unobserved`. Not in the lab (its dates are 1999 to 2003).

## $STANDARD_INFORMATION forms and attribute flags [NTFS-VAL-INFO-001, NTFS-VAL-INFO-004, NTFS-VAL-INFO-005]

- NTFS-VAL-INFO-001: `unobserved` whether Server 2025 writes the 48-byte form anywhere (format's system files are the candidates). Upgraded 1.2 volumes: `documented` for Server 2003, a different header style for new files after the 3.0 to 3.1 upgrade (web:ntfs-how-works.txt:642).
- NTFS-VAL-INFO-004: change times or attributes through one hard link, or after the flush. Lab B:433-449, B:754-756. Which copies go stale is `unobserved`.
- NTFS-VAL-INFO-005: `attrib` or `SetFileAttributesW`. Lab sets read-only, hidden, system, normal (B:269-273); temporary, offline and not-content-indexed are not in the lab.

## Times of last access: NtfsDisableLastAccessUpdate

Value 1: see `windows.md`, "fsutil behavior set". No stub of these areas needs it.

- `documented`: from Windows 10 1803 the value is a bit field, 0x1 = disabled, with a size-threshold companion value (fsa:6766-6771). Updated only at close (fsa:6765).

## icacls, cacls, security descriptors [NTFS-VAL-SECURITY-001, NTFS-VAL-SECURITY-002, a removed case (file with both a non-zero security ...), NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-004, NTFS-VAL-SECURITY-005, NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007]

- `documented` (NT 4.0): `cacls` shows and changes ACLs of NTFS files and folders (web:nt4rk-ch22.txt:750-751). `icacls` syntax is `unobserved`.
- All on-disk forms are `unobserved`.
- NTFS-VAL-SECURITY-001: any ACL change on a 3.x volume. Lab B:562-591. NTFS-VAL-SECURITY-005: the same; SIDs of several lengths.
- NTFS-VAL-SECURITY-002: system files of a format; whether a large ACL on a user file is stored in the record is `unobserved`.
- a removed case (file with both a non-zero security ...): reported only after repair; no known route.
- NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-004: thousands, resp. many, distinct descriptors. Lab makes about 20 (B:580-590), likely too few for NTFS-VAL-SECURITY-003.
- NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007: a null or empty DACL, object, callback, label and resource ACEs need the security API; no pinned page, `unobserved`. Not in the lab.

## mklink /D /J and symbolic link API [NTFS-VAL-REPARSE-001, NTFS-VAL-REPARSE-002, a removed case (junction or symbolic link that points ...)]

- `documented`: NTFS has hard links, junctions and symbolic links (fileio/hard-links-and-junctions.md:12). A symbolic link target with a device name is absolute, otherwise relative (sdk/winbase/nf-winbase-createsymboliclinkw.md:86-87); unprivileged creation needs Developer Mode (:134).
- `mklink` syntax and the substitute and print names are `unobserved`.
- NTFS-VAL-REPARSE-001: `/J` (Lab B:455-457); a volume mount point (`mountvol`) is not in the lab. NTFS-VAL-REPARSE-002: `/D` and file links, relative and absolute (B:457-458). a removed case (junction or symbolic link that points ...): a junction to its parent; not in the lab.

## fsutil reparsepoint, FSCTL_SET_REPARSE_POINT [NTFS-VAL-REPARSE-003, NTFS-VAL-REPARSE-006, NTFS-VAL-REPARSE-007]

- `documented`: set, get and delete with `FSCTL_*_REPARSE_POINT` (fileio/reparse-point-operations.md:19-21). At most 16 KB of data; a folder must be empty when the point is set; children are allowed only with the directory bit set; reparse points and EAs exclude each other (fileio/reparse-points.md:22-24).
- `fsutil reparsepoint` syntax is `unobserved`.
- NTFS-VAL-REPARSE-003: a target near 16 KB. NTFS-VAL-REPARSE-006: a tag with the directory bit on a folder, then add children. NTFS-VAL-REPARSE-007: a non-Microsoft tag with a GUID. Placement `unobserved`; none in the lab.

## WSL reparse tags and metadata [NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-008]

- `documented`: `LX_SYMLINK` 0xA000001D, `LX_FIFO`, `LX_CHR`, `LX_BLK` (fscc:546, :554-556); the last three have no defined structure.
- Route: create them from WSL on a Windows volume, or set the reparse point directly. Both `unobserved`; the `$LX*` EA names have no pinned Microsoft source. Not in the lab.

## Cloud placeholders [NTFS-VAL-REPARSE-005]

- `unobserved`: needs a sync provider through the Cloud Files API; no pinned source. Not in the lab.

## objectid: FSCTL_SET_OBJECT_ID and create [NTFS-VAL-ATTR-005]

- `documented`: `FSCTL_SET_OBJECT_ID` sets a chosen ID and fails if the file has one or the ID is in use (sdk/winioctl/ni-winioctl-fsctl_set_object_id.md:95); `FSCTL_CREATE_OR_GET_OBJECT_ID` makes one (ni-winioctl-fsctl_create_or_get_object_id.md:52); `..._EXTENDED` changes only the user data (ni-winioctl-fsctl_set_object_id_extended.md:95). Copies do not keep IDs (fileio/distributed-link-tracking-and-object-identifiers.md:19).
- `fsutil objectid` syntax is `unobserved`. A 16-byte attribute (no birth ids) is `unobserved` from this writer.
- Lab: 64-byte IDs set on three files and a folder, one created (B:489-510).

## Extended attributes: NtSetEaFile [NTFS-VAL-EA-001, an unknown case]

- `documented`: `ZwSetEaFile` replaces the EAs of a file with a buffer of `FILE_FULL_EA_INFORMATION` (ddi/nf-ntifs-zwseteafile.md:46, :77).
- `documented`: entries aligned to 4; flag `FILE_NEED_EA` 0x80; value length 16 bits, and length 0 deletes the name; name under 255 characters without `\ / : * ? " < > | , + = [ ] ;` (fscc:2960-2977).
- So an empty EA value cannot be written through this call; it is a byte edit or another writer.
- NTFS-VAL-EA-001: several EAs, one NEED_EA. Lab B:554-555, B:558-559. an unknown case: large values, lab 4000 and 40000 bytes (B:556-557). Whether `$EA` is resident is `unobserved`.
- WSL metadata EAs: no pinned source, see the WSL section.

## cipher /E and EncryptFile (EFS without the key) [NTFS-VAL-DATA-012]

`EncryptFile` for `$EFS`: see `windows.md`, "Reparse, encryption and other attribute types".

- `documented`: all data streams are encrypted and new files in an encrypted folder are encrypted; a compressed file is decompressed first; a read-only file fails (sdk/winbase/nf-winbase-encryptfilew.md:58-59, :85-92). Compressed and system files and the root cannot be encrypted; sparse files can (fileio/file-encryption.md:18-26).
- `cipher` syntax, the `$EFS` layout and the block-wise ciphertext are `unobserved`.
- An image keeps the ciphertext and `$EFS`; the key stays with the building account. What a reader sees without it is a reader question (`windows-reader`).
- Lab B:465-487 (the build runs as LocalSystem, recipe `system`).

## fsutil usn createjournal / deletejournal

- No stub of these areas asks for it.
- `documented`: `FSCTL_CREATE_USN_JOURNAL` creates a journal stream or modifies it (sdk/winioctl/ni-winioctl-fsctl_create_usn_journal.md:102-112). Maximum size is a target, trimmed at checkpoints in allocation-delta units (fileio/creating-modifying-and-deleting-a-change-journal.md:17-19).
- `documented`: delete resets the USN of every file to zero, then removes the journal, and continues across restarts (same page:23).
- `fsutil usn` syntax and the `$UsnJrnl` layout are `unobserved`. Not in the lab.

## TxF APIs (deprecated)

- No stub of these areas asks for it.
- `documented`: Microsoft advises against TxF and says it may be removed (fileio/about-transactional-ntfs.md:11). Names: `$TXF_DATA` and `$Extend\$RmMetadata` with `$Txf`, `$TxfLog` (fscc:4407, :4435-4438). What a transaction leaves on disk is `unobserved`. Not in the lab.

## Data Deduplication

No stub of these areas asks for it. See `windows.md`, "Data Deduplication". The cmdlets are `documented` (windowsserverdocs:WindowsServerDocs/storage/data-deduplication/install-enable.md:126, run.md:21).

## A stop without dismount: what is in the log [NTFS-VAL-LOG-001, NTFS-VAL-LOG-002, NTFS-VAL-LOG-003, NTFS-VAL-LOG-005]

- `documented` (Server 2003): log records reach disk before the metadata they describe; log and metadata are flushed later, lazily; recovery redoes committed and undoes uncommitted transactions; user data is guaranteed only with write-through (web:ntfs-how-works.txt:835-847).
- Which records, tables and tail copies Server 2025 leaves is `unobserved`.
- NTFS-VAL-LOG-001: flush, change metadata, force the log by flushing one file, copy the disk. Lab: `dirtydata`, `dirtynames`, `dirtymeta` (B:89, B:674-769). A wrapped log needs far more changes than the lab makes.
- NTFS-VAL-LOG-002: uncommitted work already home cannot be chosen; only by chance in a cut-off under load.
- NTFS-VAL-LOG-003: a clean dismount (every clean lab image). Its restart flags are `unobserved`. 0xFF fill is from other tools; `CHKD` pages from chkdsk, route `unobserved`.
- NTFS-VAL-LOG-005: tail copies or a torn last page: by chance, or a byte edit. Not controlled.

## LFS 2.0 and NtfsDisableLfsUpgrade [NTFS-VAL-LOG-004, a removed case (volume not dismounted cleanly whose restart ...)]

- `documented` (written for Windows 8): NTFS upgrades the log from 1.1 to 2.0 on mount and downgrades it on a clean dismount (web:lfs-wiki.txt:34, :39-40); removable "quick removal" media are not upgraded (:41, :55); `NtfsDisableLfsUpgrade` non-zero prevents the upgrade, after a restart (:101-102).
- NTFS-VAL-LOG-004: cut off a fixed (virtual) disk with the value unset. Whether a lab disk is upgraded is `unobserved`.
- a removed case (volume not dismounted cleanly whose restart ...): `unobserved` which release or setting writes restart tables of version 0; setting the value may be a route (log 1.1), a guess.

## Broken-volume stubs [NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-005, NTFS-GRD-BOOT-006, NTFS-INV-BOOT-004, NTFS-DMG-BOOT-007, NTFS-INV-VOL-001, NTFS-GRD-VOLUME-006, NTFS-GRD-INDEX-010, NTFS-GRD-INDEX-011, NTFS-GRD-INDEX-012, NTFS-DMG-INDEX-013, NTFS-DMG-INDEX-014, NTFS-GRD-INDEX-015, NTFS-INV-IDX-007, NTFS-GRD-NAME-013, NTFS-GRD-NAME-018, NTFS-GRD-NAME-015, NTFS-VAL-EA-004, NTFS-GRD-INFO-006, NTFS-INV-INFO-002, NTFS-GRD-REPARSE-009, NTFS-INV-REP-002, NTFS-INV-SEC-001, NTFS-INV-SEC-002, NTFS-GRD-SECURITY-008, NTFS-INV-LOG-001, NTFS-GRD-LOG-007, NTFS-GRD-LOG-008]

No Windows operation makes these: each is a byte edit of a sound base, and what `windows-reader` does with it is `unobserved`. Bases:

- INV-BOOT, INV-VOL, INV-UPC, INV-INFO: any formatted volume with a label and files.
- INV-IDX, INV-NAME: a large folder and a few subfolders.
- INV-EA, INV-REP, INV-SEC: the matching sections above.
- INV-LOG: a cut-off image with pending records. NTFS-INV-LOG-001 also works on a clean one.
- NTFS-DMG-BOOT-007 needs the boot copy; `unobserved` in pinned pages where format puts it.

## The lab generator (`tools/lab`): which stub each recipe makes

Recipes, VMs and the 2025 caveats: see `windows.md`, "The lab generator". The kitchen parts run in every `kitchen` recipe.

| Stubs | Lab source |
|---|---|
| an unknown case, NTFS-VAL-BOOT-003, NTFS-VAL-BOOT-004; NTFS-VAL-NAME-009, NTFS-VAL-NAME-010; NTFS-VAL-NAME-012 | every format, B:869 |
| NTFS-VAL-BOOT-003, an unknown case (by cluster and record size) | recipes `w2025-kitchen-64k`, `-512`, `-largefrs` |
| NTFS-VAL-VOLUME-001 (ASCII label only) | B:869 |
| an unknown case, NTFS-VAL-INDEX-001, NTFS-VAL-INDEX-004, NTFS-VAL-INDEX-005 | B:285-297; B:704-735 (`dirtynames`) |
| NTFS-VAL-INDEX-002, NTFS-VAL-INDEX-003 | B:285-297 in `w2025-kitchen-64k`, `-512` |
| NTFS-VAL-INDEX-007 | B:451-463, B:489-510, B:562-591 |
| NTFS-VAL-NAME-001, NTFS-VAL-NAME-002, NTFS-VAL-NAME-003 | B:512-527 (8.3 on: B:633) |
| NTFS-VAL-NAME-004 | B:529-545 |
| NTFS-VAL-NAME-008 | B:337-342, B:433-449 |
| NTFS-VAL-INFO-002 | B:275-277 |
| NTFS-VAL-INFO-004 | B:433-449, B:754-756 |
| NTFS-VAL-INFO-005 (partly) | B:269-273 |
| NTFS-VAL-SECURITY-001, NTFS-VAL-SECURITY-002, NTFS-VAL-SECURITY-005; NTFS-VAL-SECURITY-004 (maybe) | B:562-591 |
| NTFS-VAL-REPARSE-001 (junction), NTFS-VAL-REPARSE-002 | B:451-463, B:760 |
| NTFS-VAL-ATTR-005 (64 bytes) | B:489-510, B:761 |
| NTFS-VAL-EA-001, an unknown case | B:547-560, B:759 |
| NTFS-VAL-DATA-012 | B:465-487 |
| NTFS-VAL-VOLUME-004, NTFS-VAL-LOG-001, NTFS-VAL-LOG-004 (maybe) | `dirtydata`, `dirtynames`, `dirtymeta` recipes, B:674-769 |
| NTFS-VAL-LOG-003 | every clean image, B:891-894 |

Not made by any recipe: NTFS-VAL-BOOT-001, NTFS-VAL-BOOT-002; NTFS-VAL-VOLUME-002, NTFS-VAL-VOLUME-003; NTFS-VAL-NAME-005, NTFS-VAL-NAME-006, NTFS-VAL-NAME-007; NTFS-VAL-INFO-003; a removed case (file with both a non-zero security ...), NTFS-VAL-SECURITY-003, NTFS-VAL-SECURITY-006, NTFS-VAL-SECURITY-007; a removed case (junction or symbolic link that points ...), NTFS-VAL-REPARSE-003, NTFS-VAL-REPARSE-004, NTFS-VAL-REPARSE-008, NTFS-VAL-REPARSE-005, NTFS-VAL-REPARSE-006, NTFS-VAL-REPARSE-007; NTFS-VAL-LOG-002, a removed case (volume not dismounted cleanly whose restart ...); all NTFS-INV stubs. NTFS-VAL-INDEX-006, NTFS-VAL-INFO-001, NTFS-VAL-LOG-005 may occur by chance; nothing asks for them.
