# Rules for `ntfs` records

**Version:** 5, 2026-12-30: records in format 6 (cases by `TARGET-CLASS-AREA-NNN`, the areas of `areas.tsv`, readers in `readers.tsv`, causes in `causes.md`, what is not covered in `not-covered.md`). Version 4, 2026-12-30: REVIEW-1 worked in (ruling on metadata files in listings, section 7; NTFS-TXF dropped). Version 3, 2026-12-29: the scope with the user's answers (SI-140), frozen for the catalog after its pilot (areas data, record), corrected by what the server and NT 4.0 showed. **Record format:** version 6.
A rule marked (user, date) is decided. One marked (test) rests on a guess that a machine has to settle.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`. This file holds only what is specific to `ntfs`.

## 0. Run facts

- Sources: `catalog/ntfs/sources.json`, under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. The entry named as authority stands for all Microsoft documents listed there
  (`win32`, `sdk-api`, `windows-driver-docs-ddi`, `windowsserverdocs`, `ms-fscc`, `ms-fsa`, `ms-dtyp`, `ms-xca`, `ms-efsr`), class `specification`.
- Areas: the sixteen areas of `areas.tsv` (`ATTR`, `ATTRLIST`, `BOOT`, `COMPRESS`, `DATA`, `EA`, `INDEX`, `INFO`, `LOG`, `MFT`, `NAME`, `RECORD`, `REPARSE`, `SECURITY`, `VOLUME`, `WOF`), each with the older
  feature tags it took over (column `old`). A feature belongs to one area by the structure it is about: a stream's name is `NAME`'s or `DATA`'s by where its field sits; an attribute header is `ATTR`'s; an index block's
  fixup is `INDEX`'s, the method `RECORD`'s; the reparse data of WOF and deduplication is `WOF`'s or `REPARSE`'s by the tag. The older tags and the case names they had are in `names.tsv`.
- Cut-off (user, 2026-12-29, SI-140): NTFS 1.2 as NT 4.0 writes it. Versions 1.0, 1.1 and 2.x are out.
- Audit wave limit: three whole-catalog waves (user brief, 2026-12-29), plus the targeted wave of a fix round within them.

## 1. Scope

- In: NTFS 3.1 as the main part; 3.0 and 1.2 with a few cases each, for what a reader does differently; damaged forms. Data Deduplication: one or two cases of what a reader without it shows (user,
  2026-12-29).
- Test components, not combinations (SI-124). A form is a stub only when it names the mistake a plausible reader makes and what that reader then visibly returns (SI-131).
- Out (user, 2026-12-29, SI-140); reasons in the scope report, part A: partition tables; NTFS 1.0, 1.1 and 2.x; decryption of EFS files; codec internals beyond one sample per algorithm; the content of `$LogFile` other
  than its effect; quotas and USN records other than how the files are listed; the WIM provider of WOF; hibernation; open TxF transactions; the deduplication chunk store.

**What is valid.** In this order, and every record names the step it rests on:
1. A Microsoft document defines it: it decides, except where the document contradicts every Windows image at hand. That is an erratum, noted here (section 7).
2. No Microsoft document: what the reference Windows writes by itself is valid (user, 2026-12-29, SI-140).
3. Neither: two unrelated witnesses agree. Witness groups: Paragon's `fs/ntfs3`; the Linux-NTFS family (`fs/ntfs`, `ntfs-3g`, `linux-ntfs-docs`), counted once; `libfsntfs`; `sleuthkit`; `rust-ntfs`.
4. Else the answer is what the reference Windows shows, recorded as `observed`, with its build number. One observation on one image is enough for the answer, never for a rule on what is damaged.
5. Windows and a document or all witnesses disagree: a question to the user (user, 2026-12-29, SI-140).

**Versions 1.2 and 3.0** (user, 2026-12-29, SI-140): before step 4 comes the listing the writing Windows made of its own volume, recorded as `observed by the writer`. The latest Windows then confirms it. For 3.0 that is a listing of the volume as it is. For 1.2 it cannot be: the server refuses 1.2 read-only and makes it 3.1 on a writable mount, so its listing is of the files after the upgrade, marked so, and never of the version, the system files or the descriptors' place. A difference that the upgrade does not explain is a question to the user.

## 2. Writers

- Reference writer: Windows Server 2025 Standard without desktop, kept at one build for the whole target (`windows` and its tools in `sources.json`). For 1.2 `windows-nt4`; for 3.0 and the upgraded volume `windows-2000` (user, 2026-12-29, SI-140).
- The old releases run in QEMU, the server on Hyper-V. QEMU is only the computer: it writes nothing and judges nothing (user, 2026-12-29, SI-140).
- The programs of `tools/lab` (Lasse D., Olof Lagerkvist) make small images of one form each, and are named as the writer's tool. The large images of `dataset/ntfs` are not fixtures (user, 2026-12-29, SI-140).
- Machines, job files and checks: `.claude/skills/corpus-ntfs/machines/README.md`.
- Reference reader: `windows-reader`, the same release and build.
- Common writers: `ntfs-3g`, `mkntfs`, the Linux drivers. They make bases for byte edits; what they write is judged like any other volume.
- Closed-writer base dumps: yes. All bases from Windows are images with a build log, the release and build number, and the settings of section 4.

## 3. Checker and verdict mapping (test)

- Checker: `chkdsk X:` without `/f` on the latest server release, on a disk attached read-only.

| Verdict | exit code |
|---|---|
| clean | 0 |
| problem found | 2 or 3: told apart by the raw log text, kept but not parsed |
| aborted | no exit code, a stop of the guest, or the time limit |

- **The old systems decide nothing** (user, 2027-01-02): Windows Server 2025 is the one reference reader. The rows of `windows-nt4` and `windows-2000` in `readers.tsv` say how these systems read the disks that they wrote, for information only; `README.md` lists where they differ from the server. Their own `chkdsk` finds no problem on these disks.
- A repair run (`chkdsk /f`) only on a throwaway child: exit 0, 1, 2 or 3. A 1.2 volume is already 3.1 after the writable mount it needs (S4); `/f` then writes a new `$UpCase` and a larger log (exit 1). It never sees an original.
- On a volume of Windows 2000 or NT 4.0 the read-only run ends with 3 because of the old `$UpCase`: no damage. The raw text has to name nothing else (NT 4.0: `$AttrDef` too).
- chkdsk judges structure. It never decides an answer: the answer comes from section 1.
- On a volume of NT 4.0 it is no checker: it calls every sound one faulty, for its `$AttrDef` and `$UpCase` (exit code 3); after the server's upgrade still for its `$UpCase`.
- **Read-only or child:** read-only only for a volume whose log is clean. Read-only, the server lists an unclean volume without replaying its log and without any error, so that listing is wrong and is never taken.
- The reader's open step and read: attach a copy, mount, list every folder, read every stream, and take the fields of section 8.
- A volume that was not closed cleanly has one right answer: the volume after replay (SI-129) (user, 2026-12-29, SI-140), taken on a writable child of the image. A reader that refuses it with a clear message fails, and is recorded apart from one that shows wrong files. The expected state comes from the job: finished steps whole, the unfinished one
  absent. That holds for structures. Contents still in memory at the cut are lost: small files then had their size and zeros after NT 4.0's own replay. So a job lets the contents reach the disk before the steps that only the log holds. Windows confirms the job's files; what else it lists is compared with a clean twin mounted the same way, and what both have is the mount's own.
- **The listing describes the stored disk**, never what Windows wrote to the child. `ntfs:free_clusters` is Windows' number where it mounts the disk read-only, else the count of free bits of the stored `$Bitmap`: Windows' read-only number is that count on every disk that gave one.
  The version, the dirty bit, the valid length of `$MFT`, the version of the log and the root's times are the stored ones too, and objects that the mount made are left out. Where a log was replayed, files, folders and free clusters are those after the replay. The number then comes from Linux ntfs3 on a throwaway copy, where statfs and the `$Bitmap` after the unmount agree; NTFS-VAL-LOG-002 has none, because the replay of ntfs3 loses a file that Windows keeps. `space` holds the same numbers in bytes. `storedview.py` checks every listing against its disk.
  Even of a volume mounted read-only Windows gives the log version that it would write, so that value is the stored one everywhere. On NTFS-VAL-RECORD-016 Windows counts two clusters more: its mount frees those of the deleted file that waits in `$Extend\$Deleted`. The stored `$Bitmap` and the replay of ntfs3 agree, and the listing has their number.
- The walk: all folders before any file is opened; every open with `FILE_FLAG_OPEN_REPARSE_POINT`; never through a reparse folder, whose own children (tags with the directory bit) are listed through that
  handle. Only the content of WOF and deduplicated files is read a second time without the flag, under a key of its own.
- Sector size: images with 4096-byte sectors go to Windows as VHDX with 4096-byte logical sectors, to Linux through a loop device of that sector size.
- A guest that stops or hangs is an observation of the image (`crash`, `hang`), recorded after it happened twice from a fresh start.

## 4. Key mapping and build host

- Option keys: `format:<option>`, `compact:<option>`, `convert:<option>`, `chkdsk:<option>`, `fsutil:<command>`, `mkntfs:<option>`.
- Settings of the machine that change what NTFS writes are options of the build and are recorded with each image: `NtfsDisable8dot3NameCreation`, `NtfsDisableLastAccessUpdate`,
  `NtfsDisableLfsUpgrade`, `NtfsDisableCompression`, `NtfsMftZoneReservation`, `NtfsAllowExtendedCharacterIn8dot3Name`, and the self-healing flags of the volume.
- Actions, not settings: `fsutil`'s set commands on one file or volume; a stop without a dismount.
- Times, serial numbers, security ids and object ids are recorded, not controlled. Each image has a disk signature of its own.

## 5. Reference kinds

- `sector N of the volume`; `the boot sector`; `the copy of the boot sector`
- `file record N` (by the runs of `$MFT`); `mirror record N`; `byte N of file record N after its fixups are undone`
- `attribute T, name S, instance I of file record N`; `the k-th run of that attribute`
- `the index root of folder P`; `index block with VCN N of folder P`; `the k-th entry of that node`
- `cluster N`; `the bit of cluster N in $Bitmap`; `restart page 0 or 1 of $LogFile`

Edit values (orchestrator, 2026-12-29, decided by the user's brief: the notation the scripts take): Phase 2 writes every edit with `tools/corpus/common/poke.py`, which takes an offset (decimal, `0x` hex, or a sum `a+b`) and bytes as hex. So a `value` is one of: an integer in decimal or `0x` hex, written as its little-endian bytes over the edit's `size` (a negative one in two's complement); bytes as hex pairs separated by spaces, with or without `0x` (`0x41 0x00`, `41 00`), written in that order; `utf16le:"text"`, its UTF-16LE bytes; `fill 0xNN`, that byte over the edit's `size`; `copy of <reference kind> bytes <a>..<b>` of the same base; or an expression of fields stored in the base (`used - 4`, `stored hash + 1`, `4 * BytesPerFileRecordSegment`), read from the base before the edit, never of values Windows chose at run time. Nothing else goes in `value`: a remark belongs in `how`.

Derived values an edit can leave stale (each edit says `recompute`, `leave-stale` or `none`): the fixups of the record or block edited; the mirror of records 0 to 3; the copy of the boot sector; the
copy of an `$SDS` block and its hash; the name's copies of sizes, times and flags in the index entry; the CRC in `$UpCase:$Info`.

## 6. Objects and granularity

- Objects: `boot sector`, `volume`, `mft`, `file record`, `attribute`, `attribute list`, `run list`, `stream`, `compression unit`, `folder index`, `file name`, `up-case table`, `standard information`,
  `security store`, `security descriptor`, `reparse point`, `extended attribute`, `object id`, `log file`, `change journal`.
- One case per on-disk form that changes what a reader does. Sector, cluster and record size are settings (`variants`), a case of their own only where a structure's position or decoding changes.

## 7. Format-specific rulings

- A reader lists what a user sees. Metadata files (records below 16 and what `$Extend` holds for the system) are compared only where a case is about them, and then only for readers that can show them (coordinator, 2026-12-30, review 1).
- Known errata of Microsoft's pages: `UpdateSequenceArraySize` is called a number of bytes and is a count of 16-bit words; `$OBJECT_ID` is given with 64 bytes on one page and may be 16.
- A data run whose LCN offset field has width 0 is sparse (a hole); a run whose computed LCN is 0 with a non-zero offset width is cluster 0: `$Boot`'s own run, which the current Windows writes on every volume, since the boot sector is cluster 0 (and so did NT 4.0). The DevNotes sentence that a CurrentLcn of 0 means unallocated (win32 attribute-record-header.md:263) is read as the width-0 case: a reader that takes LCN 0 for a hole loses `$Boot` (orchestrator, 2026-12-29, by what the current Windows writes).
- Attribute types 0x40 and 0xC0 mean `$VOLUME_VERSION` and `$SYMBOLIC_LINK` on 1.2, `$OBJECT_ID` and `$REPARSE_POINT` from 3.0 on: a reader decides by the volume's version (described: `linux-ntfs-docs` attributes/index.html).
- Microsoft's `USN_RECORD_V2` has a `SecurityId`; from `FSCTL_READ_FILE_USN_DATA` it was 0 for every object. It is not in the view.
- An unclean volume of NT 4.0 or Windows 2000: its own Windows replays the log, the reference Windows does not and says nothing (`.corpus-work/ntfs/for-catalog.md`). Out: no case and no fixture; replay is tested on volumes the current Windows writes. NT 4.0's by the user (2026-12-29, SI-143); Windows 2000's (`w2k-unclean`) is left out the same way, pending the user's answer.
- A hole may be a run with a stored offset that comes to cluster -1: NT 4.0's `$BadClus:$Bad`. It is the first run there, so whether the offset or the cluster is -1 is not known.
- On 3.0 every record has its fixups at 0x2A and no number of its own, as on 1.2.
- A 1.2 volume upgraded by Windows 2000 says 3.0 and has the same mixture as the next line.
- The version does not tell the form of the files: a 1.2 volume that the reference Windows upgraded says 3.1, and its user files keep 48 bytes of `$STANDARD_INFORMATION` and a descriptor of their own.
- An index block may lie in two runs when a cluster is smaller than the block: Windows 2000 writes it so. A reader maps every cluster of it.
- User files may begin below record 24 (NT 4.0's `convert`: 17).
- The version number is no proof of the writer: `format.com` of the server writes 1.2 and leaves the upgrade to the first mount (bit 0x4 of the volume's flags).
- `$FILE_NAME` in an index holds bit 0x40000 for a file with extended attributes, and 0x10000000 for a folder. Windows shows neither: 0x10 for the folder, nothing for the other. It states the size of the extended attributes 4 bytes larger than stored.
- Compressed units without clusters are zeros, not holes, in a file that is compressed but not sparse: Windows reports the whole file as allocated.
- An image is the whole partition, with its last sector: the copy of the boot sector is there, outside the size in the boot sector.
- An image shows the mistake it is for: every volume has a label, a file in the root, a file in a folder that needs index blocks, and a file with two runs or more, unless the form forbids it.
- A file whose data a reader cannot produce (EFS without a key, deduplication, a WOF or cloud form it lacks) is listed, and reading it gives an error or a mark on that stream (user, 2026-12-29, SI-140). Zeros or ciphertext given
  as the content are wrong. Everything else on the volume still reads.

## 8. Scoped view keys

The lister (`machines/server/tool/Lister.cs`) writes the keys of `_shared/fixture.md` section 4 and these. Sizes, times and flags have two places: the common keys and `ntfs:attributes` are the record's, `ntfs:index` is the folder's copy; they are never mixed.

The registry (the engine's, one key a row; Source `reader` is the Windows lister):

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `ntfs:index` | Entry: the index entry's size, allocated, four times, attributes and ea_size or reparse_tag; the root has none | `object` | object | `reader` |
| `ntfs:index_after` | Entry: the index entry after every file was opened, where it changed | `object` | object | `reader` |
| `ntfs:short_name` | Entry: the 8.3 name of this name | `text` | name | `reader` |
| `ntfs:links` | Entry: all long names of the object | `object` | list of paths | `reader` |
| `ntfs:path_raw` | Entry: the whole path as UTF-16 where a part of it is not valid UTF-16 | `text` | hex | `reader` |
| `ntfs:attributes` | Entry: the record's file attribute flags | `object` | list of names | `reader` |
| `ntfs:allocated` | Entry: allocated length of the unnamed stream | `number` | bytes | `reader` |
| `ntfs:valid_length` | Entry: valid data length of the unnamed stream | `number` | bytes | `reader` |
| `ntfs:streams` | Entry: per named stream size, allocated, runs, content | `object` | object by stream name | `reader` |
| `ntfs:runs` | Entry: runs of the unnamed stream: first cluster of the file, cluster of the volume or -1, count | `object` | list of [vcn, lcn, count] | `reader` |
| `ntfs:security_descriptor` | Entry: the self-relative security descriptor | `text` | hex | `reader` |
| `ntfs:reparse` | Entry: reparse tag, data and print name | `object` | object | `reader` |
| `ntfs:object_id` | Entry: the object id | `text` | hex, 64 bytes | `reader` |
| `ntfs:usn` | Entry: the record's USN | `number` | integer | `reader` |
| `ntfs:compression` | Entry: compression of the object | `text` | none or lznt1 | `reader` |
| `ntfs:case_sensitive` | Entry: a folder's case-sensitive flag | `text` | boolean | `reader` |
| `ntfs:content_through_reparse` | Entry: size and content of a WOF or deduplicated file as the filter gives it | `object` | object | `reader` |
| `ntfs:version` | Volume: NTFS version of FSCTL_GET_NTFS_VOLUME_DATA | `text` | major.minor | `reader` |
| `ntfs:dirty` | Volume: the dirty bit | `text` | boolean | `reader` |
| `ntfs:clusters` | Volume: total clusters | `number` | clusters | `reader` |
| `ntfs:free_clusters` | Volume: free clusters | `number` | clusters | `reader` |
| `ntfs:cluster_size` | Volume: bytes per cluster | `number` | bytes | `reader` |
| `ntfs:record_size` | Volume: bytes per file record | `number` | bytes | `reader` |
| `ntfs:mft_cluster` | Volume: first cluster of $MFT | `number` | cluster | `reader` |
| `ntfs:mft_mirror_cluster` | Volume: first cluster of $MFTMirr | `number` | cluster | `reader` |
| `ntfs:mft_valid_length` | Volume: valid length of $MFT | `number` | bytes | `reader` |
| `ntfs:volume_errors` | Volume: what the server refused when asked about the volume, by call | `object` | object | `reader` |
| `ntfs:file_system_name` | Volume: the name the running driver says | `text` |  | `reader` |
| `ntfs:longest_name` | Volume: the longest name the running driver says | `number` | UTF-16 units | `reader` |
| `ntfs:volume_features` | Volume: the flags the running driver says | `object` | list or object | `reader` |
| `ntfs:reserved_clusters` | Volume: clusters the running driver reserves | `number` | clusters | `reader` |
| `ntfs:physical_sector_size` | Volume: physical sector size the running driver says | `number` | bytes | `reader` |
| `ntfs:log_version` | Volume: $LogFile version of the newer restart page; none in a log that was never used | `text` | major.minor | `reader` |

### 8.1 Who else shows a value

"Confirmed by" says who else shows the value in the proof set: `ours` is `rawntfs.py`, which is no outside reader.

| Key | Holds | Confirmed by |
|---|---|---|
| `ntfs:index` | the index entry's `size`, `allocated`, four times, `attributes`, and `ea_size` or `reparse_tag`; the root has none | libfsntfs (times, flags), ours |
| `ntfs:index_after` | only with `again`: the same after every file was opened, where it changed | nobody |
| `ntfs:short_name`, `ntfs:links` | the short name of this name; all long names of the object | link count: The Sleuth Kit; the rest ours |
| `ntfs:path_raw` | the whole path as UTF-16 in hex, where a part of it is not valid UTF-16 | libfsntfs, ours |
| `ntfs:attributes`, `ntfs:allocated`, `ntfs:valid_length` | flags; allocated and valid length of the unnamed stream | flags: libfsntfs, ntfs3; the rest ours |
| `ntfs:streams` | per named stream `size`, `allocated`, `runs`, `content` | size and content: The Sleuth Kit, libfsntfs; the rest ours |
| `ntfs:runs` | `[first cluster of the file, cluster of the volume or -1, count]` | ours |
| `ntfs:security_descriptor` | the self-relative descriptor in hex, compared entry by entry | libfsntfs, ntfs3, ours |
| `ntfs:reparse`, `ntfs:object_id`, `ntfs:usn`, `ntfs:compression`, `ntfs:case_sensitive` | tag, data and print name; 64 bytes; the record's USN; `none` or `lznt1`; a folder's flag | link text: libfsntfs, ntfs3; the rest ours |
| `ntfs:content_through_reparse` | size and content of a WOF or deduplicated file as the filter gives it | WOF: libfsntfs, ntfs3; deduplication: the job |
| volume: `ntfs:version`, `ntfs:dirty`, `ntfs:clusters`, `ntfs:free_clusters`, `ntfs:cluster_size`, `ntfs:record_size`, `ntfs:mft_cluster`, `ntfs:mft_mirror_cluster`, `ntfs:mft_valid_length` | from `FSCTL_GET_NTFS_VOLUME_DATA`; of a disk listed on a writable child as section 3 says | sizes and places: The Sleuth Kit; version and free clusters: ntfsinfo; ours |
| volume: `ntfs:log_version` | the stored restart pages | ours |
| volume: `ntfs:file_system_name`, `ntfs:longest_name`, `ntfs:volume_features`, `ntfs:reserved_clusters`, `ntfs:physical_sector_size` | what the running driver says; not a property of the image | nobody |
