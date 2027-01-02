# Trace: the closed reference writer, Windows Server 2025

The reference writer is closed (rules.md section 2). Nothing here was run or observed.

- `documented`: a Microsoft document says it, at the pointer. It says what Microsoft states, not what was seen on a volume.
- `unobserved`: no pinned Microsoft source says it. Phase 2 observes it.
- `web:` = `.corpus-work/ntfs/web/`. Old-release pages (NT, 2000, 2003) say nothing certain about Server 2025.
- The command reference pages for `format`, `compact`, `convert` and `fsutil` are not in the pinned sources (the `windows-commands` folder of
  `windowsserverdocs` holds no such page). Their switches are `unobserved` unless another page names them.
- `B:` = `tools/lab/src/LabFixtures.Ntfs/NtfsBuilder.cs`. "Lab" lines say what the generator asks Windows to do; the on-disk form that results is `unobserved`.

## format /FS:NTFS /A: (cluster size) [NTFS-VAL-COMPRESS-006, NTFS-VAL-MFT-003]

- `documented`: default 4 KB; 8 KB to 2048 KB exist, with the largest volume for each (windowsserverdocs:WindowsServerDocs/storage/file-server/ntfs-overview.md:30-43).
- `documented`: 512 bytes is the smallest; above 64 KB only from Windows 10 1709 and Server 2019 (ms-fsa:ms-fsa.txt:6732 note <2>).
- `documented`: an older release refuses to mount a larger cluster size than it supports, `STATUS_UNRECOGNIZED_VOLUME` (ntfs-overview.md, after line 43).
- `documented`: `/A:64k` (ntfs-overview.md:60-64). Other spellings are `unobserved`.
- `documented`: compression unit is the lesser of 64 KB and 16 clusters; 64 KB for sparse and encrypted files (ms-fsa.txt:6734 note <4>).
- `documented` (Server 2003 and older): no compression above 4 KB clusters (web:ntfs-how-works.txt:119). On Server 2025 with 128 KB-2 MB clusters, what compression, WOF and EFS do is `unobserved`.
- NTFS-VAL-COMPRESS-006 (clusters under 4 KB): route `/A:512`, `/A:1024`, `/A:2048`, then compress. The chunk size 4 KB is `documented` (ms-fsa.txt:6735 note <5>).
- NTFS-VAL-MFT-003: a cluster smaller than the record comes from `/A:512` (or `/L` with small clusters). A record split over two runs of `$MFT` is `unobserved`.

## format /L (large file records) [an unknown case]

- `documented`: `/L` formats a large File Record Segment volume; `Format-Volume -UseLargeFRS` does the same (ntfs-overview.md:52-64).
- The record size it gives (4096) and the 9 update sequence entries are `unobserved` here.

## format /C /S: /Q /V:

- All `unobserved` (no pinned command page): whether `/C` sets compression on the root, what `/S:` states allow or forbid short names or other features, what `/Q` leaves of old content, the label of `/V:`.

## Defaults by volume size

- `documented` for Server 2025: only "4 KB (default size)" (ntfs-overview.md:34). A table by volume size for this release is `unobserved`.
- `documented` (Windows NT): 512 B up to 512 MB, 1 KB to 1 GB, 2 KB to 2 GB, 4 KB to 4 GB, 8 KB to 8 GB, 16 KB to 16 GB, 32 KB to 32 GB, then 64 KB (web:kb-q140365.txt:32-41; record size always 1 K, :64).
- `documented` (Server 2003): 512 B for 7-512 MB, 1 KB to 1 GB, 2 KB to 2 GB, 4 KB to 2 TB (web:ntfs-how-works.txt:94-107).
- `documented`: short names are off by default on a volume formatted by Windows Server 2008 R2 or later, on for the system volume (ntfs-overview.md:70).

## What every format leaves [an unknown case, NTFS-VAL-DATA-009, a removed case (the metadata files in the reserved ...), an unknown case, NTFS-VAL-RECORD-009, an unknown case, NTFS-VAL-MFT-004]

Route for all: a plain format. All forms `unobserved` from Microsoft documents.

- an unknown case (`$Boot` run at cluster 0) and NTFS-VAL-DATA-009 (`$BadClus:$Bad` one hole): made by format.
- a removed case (the metadata files in the reserved ...) (metadata files named and indexed) and an unknown case (records 12-15 in use without names): made by format.
- NTFS-VAL-RECORD-009 (flags 0x0004, 0x0008): `$Extend` files and view indexes; made by format.
- an unknown case (`$MFTMirr` stale past record 4): a large-cluster format (`/A:64k`) then use. Whether it goes stale is `unobserved`.
- NTFS-VAL-MFT-004 (`$MFT` allocated above initialized size): `unobserved`.

## Ordinary writing (copy, create, grow, delete) [NTFS-VAL-DATA-001, NTFS-VAL-DATA-002, an unknown case, an unknown case, NTFS-VAL-DATA-006, NTFS-VAL-INFO-004, NTFS-VAL-DATA-007, NTFS-VAL-RECORD-008, an unknown case, NTFS-VAL-ATTR-001, NTFS-VAL-RECORD-001, an unknown case, an unknown case, NTFS-VAL-RECORD-004, NTFS-VAL-RECORD-006, NTFS-VAL-RECORD-007, NTFS-VAL-RECORD-008]

- NTFS-VAL-DATA-001, resident data: resident files are an NTFS concept (ms-fsa.txt:6937 note <111>, `documented`); when a value stays resident is `unobserved`.
- NTFS-VAL-DATA-002, run field widths: `unobserved`. Wide LCN deltas need a large volume with fragmented files; the writer's choice of width cannot be set.
- an unknown case, backward run: `unobserved`; interleaved appends or a nearly full volume.
- an unknown case, allocation above size: cluster slack. Preallocation behaviour is `unobserved`.
- NTFS-VAL-DATA-006, empty non-resident stream: `unobserved`; write large, then truncate to 0.
- NTFS-VAL-INFO-004, stale `$FILE_NAME` sizes: `unobserved`; write through one hard link, read the other folder's index.
- NTFS-VAL-DATA-007, NTFS-VAL-RECORD-008, NTFS-VAL-ATTR-001, named streams on files and folders: create `name:stream` (route; `unobserved` form). Zone.Identifier content is written by applications.
- an unknown case, odd or 255-character stream names: which characters Windows accepts through its API is `unobserved`.
- NTFS-VAL-RECORD-001, an unknown case: any volume holds these; the placement across stride ends cannot be chosen, `unobserved`.
- an unknown case, NTFS-VAL-RECORD-004, NTFS-VAL-RECORD-007: delete, rename and re-create files. Remnants and sequence numbers are `unobserved`.
- NTFS-VAL-RECORD-006: any file that needs extension records (see the attribute list section).
- NTFS-VAL-RECORD-008: a named stream on a folder.

## Attribute lists and `$MFT` growth [NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, NTFS-VAL-ATTRLIST-003, an unknown case, NTFS-VAL-ATTRLIST-004, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006, NTFS-VAL-ATTRLIST-002, NTFS-VAL-MFT-001, NTFS-VAL-MFT-002, an unknown case]

All `unobserved`: no pinned document says when the writer adds a list, moves it out of the record or splits an attribute.

- NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-003, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006: routes are many hard links, many named streams, a heavily fragmented sparse file.
- NTFS-VAL-ATTRLIST-002: enough of the above that the list leaves the record. an unknown case: order of pieces cannot be chosen. NTFS-VAL-ATTRLIST-002: end of list is a property of any list.
- NTFS-VAL-ATTRLIST-004 and an unknown case: a large, fragmented compressed file.
- NTFS-VAL-MFT-001: create very many files with the volume's free space fragmented. NTFS-VAL-MFT-002: the same, pushed further; may not be reachable in a small image.

## File hard links: fsutil hardlink [NTFS-VAL-ATTRLIST-005]

- `documented`: `CreateHardLinkW`, NTFS only, files not folders (sdk-api:sdk-api-src/content/winbase/nf-winbase-createhardlinkw.md:63), at most 1023 per file (:104), one security descriptor for all links (:123).
- `documented`: hard links exist on NTFS (ms-fsa.txt:6731 note <1>). The `fsutil hardlink` syntax is `unobserved`.

## compact /C /U /S; FSCTL_SET_COMPRESSION (LZNT1) [NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case, NTFS-VAL-COMPRESS-003, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-005, an unknown case, NTFS-VAL-COMPRESS-007, NTFS-VAL-COMPRESS-008, NTFS-VAL-COMPRESS-009, an unknown case, an unknown case]

- `documented`: LZNT1 is the only algorithm and the default (sdk-api:sdk-api-src/content/winioctl/ni-winioctl-fsctl_set_compression.md:93); a folder only sets the default for new files (:103); limit 30 GB uncompressed (:107).
- `documented`: 16-cluster units; a unit that saves no cluster is stored raw (ms-fscc:ms-fscc.txt:2813); unused clusters show as LCN -1 extents (:1550).
- `compact /C /U /S` switches are `unobserved`; they are taken to reach the same control code, also `unobserved`.
- NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case: compressible content; unit stored raw: random content; wholly sparse unit: long zero run. Allocation forms `documented` in part (above), layout `unobserved`.
- NTFS-VAL-COMPRESS-003, NTFS-VAL-COMPRESS-004, NTFS-VAL-COMPRESS-005, an unknown case: content-dependent chunk and run layout; route = compressed file with mixed content or partial rewrites; `unobserved` which content gives each.
- an unknown case: size not a multiple of the unit. NTFS-VAL-COMPRESS-007: small file in a compressed folder. NTFS-VAL-COMPRESS-008: compressed folder. All `unobserved` on disk.
- NTFS-VAL-COMPRESS-009 and an unknown case (compressed and sparse, TotalAllocated field): compress, then `FSCTL_SET_SPARSE`; `unobserved`.

## compact /EXE:XPRESS4K|8K|16K|LZX (WOF) [NTFS-VAL-WOF-001, NTFS-VAL-WOF-003, NTFS-VAL-WOF-002, NTFS-VAL-WOF-003, NTFS-VAL-WOF-004, NTFS-VAL-WOF-005, an unknown case]

- `documented`: the WOF file provider has XPRESS 4K, 8K, 16K chunks and LZX 32K chunks, meant for data that will not be modified; opening for write is treated specially (windows-driver-docs-ddi:wdk-ddi-src/content/ntifs/ns-ntifs-_file_provider_external_info_v1.md:66-69).
- `documented`: reparse tag `IO_REPARSE_TAG_WOF` 0x80000017 (ms-fscc.txt:524).
- The `compact /EXE` switch, the named stream `:WofCompressedData`, the sparse unnamed stream and the chunk table are `unobserved` (no Microsoft source).
- NTFS-VAL-WOF-001, NTFS-VAL-WOF-003, NTFS-VAL-WOF-002: `/EXE` with each algorithm. NTFS-VAL-WOF-003: a file of one chunk or less. NTFS-VAL-WOF-004: incompressible chunks (Windows may refuse the file). NTFS-VAL-WOF-005: 4 GiB or more; needs a large volume. an unknown case: a very small result stream. All `unobserved`.

## fsutil sparse setflag / setrange [NTFS-VAL-DATA-003, an unknown case, NTFS-VAL-DATA-005, NTFS-VAL-DATA-008]

- `documented`: `FSCTL_SET_SPARSE` sets or clears the sparse attribute (sdk-api:sdk-api-src/content/winioctl/ni-winioctl-fsctl_set_sparse.md:95); clearing needs a file with no sparse regions on Vista to 2008 R2 (:97).
- `documented`: `FSCTL_SET_ZERO_DATA` may deallocate in a sparse or compressed file (ni-winioctl-fsctl_set_zero_data.md:52); on a non-sparse file it writes zeros and allocates (:95 and the text after it).
- `documented`: only NTFS, ReFS and UDFS have sparse files (ms-fsa.txt:6830 note <38>).
- The `fsutil sparse` syntax is `unobserved`.
- NTFS-VAL-DATA-003: allocated, hole, allocated. an unknown case: any sparse file. NTFS-VAL-DATA-005: set sparse, write past 4 GiB. NTFS-VAL-DATA-008: the compression unit field of a sparse file; the 64 KB unit is `documented` (ms-fsa.txt:6734), the on-disk value `unobserved`.

## fsutil file setvaliddata [NTFS-VAL-DATA-004]

- `documented`: `SetFileValidData` needs `SE_MANAGE_VOLUME_NAME` and works on no network, compressed, sparse or transacted file (sdk-api:sdk-api-src/content/fileapi/nf-fileapi-setfilevaliddata.md:70-73); the new length is above the current valid length and below the file size (:80).
- NTFS-VAL-DATA-004: it only raises the valid length, so the tail below comes from extending a file without writing it (`SetEndOfFile`), then optionally `setvaliddata` part way. That extending leaves the valid length behind is `unobserved`; valid data length as a concept is `documented` (ms-fsa.txt:7046 note <189>).

## setshortname and fsutil 8dot3name

- `documented`: `SetFileShortNameW` on NTFS; fails for a taken name (sdk-api:sdk-api-src/content/winbase/nf-winbase-setfileshortnamew.md:54, :81); needed `SE_RESTORE_NAME` before Windows 10 1903 (:87).
- `documented`: aliasing can be disabled per volume from 2008 R2 (win32:desktop-src/FileIO/naming-a-file.md:66; ntfs-overview.md:70). `fsutil 8dot3name` syntax is `unobserved`.
- No data or record stub of the pilot needs them (they are names-area forms).

## fsutil behavior set

- disablelastaccess: `documented` registry value `NtfsDisableLastAccessUpdate`, 1 = off (ms-fsa.txt:6765 note <17>).
- disable8dot3: `documented` value `NtfsDisable8dot3NameCreation` (web:w2k-ntfs.txt:313; old release).
- disablecompression: `documented` value `NtfsDisableCompression`, needs a reboot (ms-fsa.txt:6957 note <131>).
- mftzone: `documented` for NT and 2000: `NtfsMftZoneReservation`, 1 to 4 (web:w2k-disktune.txt:33). The meaning on Server 2025 and the on-disk effect are `unobserved`.
- The `fsutil behavior` syntax is `unobserved`.

## convert /FS:NTFS

- `unobserved`: no pinned page says what a converted volume looks like (MFT place, cluster size, security). web:optimizing-ntfs.txt:92 says only that converting and formatting differ in performance. No pilot data or record stub needs it.

## Registry settings of rules.md section 4

| Setting | Status |
|---|---|
| `NtfsDisable8dot3NameCreation` | `documented` (web:w2k-ntfs.txt:313) |
| `NtfsDisableLastAccessUpdate` | `documented` (ms-fsa.txt:6765) |
| `NtfsDisableLfsUpgrade` | `documented`: non-zero keeps the log at 1.1 on mount (web:lfs-wiki.txt:100-102, written for Windows 8) |
| `NtfsDisableCompression` | `documented` (ms-fsa.txt:6957) |
| `NtfsMftZoneReservation` | `documented` for old releases (web:w2k-disktune.txt:33) |
| `NtfsAllowExtendedCharacterIn8dot3Name` | `unobserved` |
| self-healing flags | `documented` that self-healing exists (ntfs-overview.md, "Increased reliability"); the flags and their effect `unobserved` |

## Data Deduplication [NTFS-VAL-REPARSE-005]

- `documented`: optimized files are replaced by a reparse point to the chunk store (windowsserverdocs:WindowsServerDocs/storage/data-deduplication/understand.md:27-40); tag `IO_REPARSE_TAG_DEDUP` 0x80000013 (ms-fscc.txt:519).
- Route: the role, `Enable-DedupVolume`, an optimization job. The sparse unnamed stream is `unobserved`.

## Reparse, encryption and other attribute types [NTFS-VAL-ATTR-002]

- NTFS-VAL-ATTR-002: `$EFS` through `EncryptFile` (sdk-api:sdk-api-src/content/winbase/nf-winbase-encryptfilew.md) or `cipher`; the `$LOGGED_UTILITY_STREAM` form and `$TXF_DATA` (transacted operations) are `unobserved`.

## Forms this writer is not asked for [NTFS-DATA-010, NTFS-VAL-ATTR-003, NTFS-VAL-RECORD-002, NTFS-VAL-RECORD-003, NTFS-VAL-RECORD-005, an unknown case]

- NTFS-DATA-010, NTFS-VAL-ATTR-003 (NTFS 1.2): writer `windows-nt4` (rules.md section 2). `unobserved`.
- NTFS-VAL-RECORD-003 (old record header): writers `windows-nt4`, `windows-2000`. `unobserved`.
- NTFS-VAL-RECORD-005 (zeroed records, seen on XP): `unobserved` for Server 2025.
- an unknown case (compression unit 0, reported from XP): no known route on Server 2025, `unobserved`.
- NTFS-VAL-RECORD-002 (4096-byte sectors): format a 4K-native virtual disk; the 512-byte stride on it is `unobserved` here.

## Broken-volume stubs [NTFS-GRD-ATTR-006, NTFS-GRD-ATTR-007, NTFS-GRD-ATTR-008, an unknown invariant, NTFS-INV-ATTR-004, NTFS-INV-ATTR-005, NTFS-INV-ATTR-006, NTFS-GRD-DATA-015, NTFS-GRD-DATA-016, an unknown invariant, NTFS-GRD-DATA-017, NTFS-GRD-DATA-018, NTFS-INV-LIST-001, NTFS-GRD-ATTRLIST-007, NTFS-INV-LIST-003, NTFS-GRD-ATTRLIST-008, NTFS-INV-LIST-005, an unknown invariant, NTFS-CHK-COMPRESS-011, NTFS-INV-LZNT-002, NTFS-INV-LZNT-003, NTFS-INV-LZNT-004, an unknown invariant, NTFS-INV-LZNT-005, NTFS-INV-LZNT-006, NTFS-DMG-MFT-008, NTFS-GRD-MFT-009, NTFS-DMG-RECORD-010, NTFS-GRD-RECORD-011, NTFS-INV-REC-003, NTFS-GRD-RECORD-012, NTFS-INV-REC-005, NTFS-INV-REC-006, NTFS-GRD-RECORD-013, NTFS-CHK-WOF-006, NTFS-GRD-WOF-007]

No Windows operation makes these: each is a byte edit of a sound base, and what `windows-reader` does with it is `unobserved`. Bases:

- INV-REC, NTFS-GRD-ATTR-006/NTFS-GRD-ATTR-007/NTFS-GRD-ATTR-008/an unknown invariant/NTFS-INV-ATTR-004/NTFS-INV-ATTR-005/NTFS-INV-ATTR-006, INV-DATA: a plain formatted volume with a few files (one fragmented, one sparse).
- INV-LIST, NTFS-GRD-MFT-009: a volume with attribute lists (sections above); NTFS-INV-LIST-005 needs a split attribute, NTFS-GRD-MFT-009 a split `$MFT`.
- NTFS-DMG-MFT-008: any volume. INV-LZNT: a compressed file. INV-WOF: a `/EXE` file.

## The lab generator (`tools/lab`)

Recipes (`tools/lab/recipes/ntfs.json`): `kitchen` on Server 2016, 2019, 2025 and vNext; on 2025 also 64 KB clusters, 512-byte clusters and large records; `dedup`, `dirtydata`, `dirtynames`, `dirtymeta`.

- Only the 2025 images come from the reference writer's release. The recipe's VM is "Server 2025 Datacenter" build 26100; rules.md asks for Standard without desktop.
- Setup: GPT and `Format` with the cluster size (B:866-870), sizes 512 to 65536 only (B:45), so no 128 KB-2 MB fixture; large records `UseLargeFRS` (B:868); image 1024 MB by default (B:44); 512-byte physical sector for small clusters (B:844), so no 4Kn image; kitchen turns 8.3 names on (B:633).

| Stubs | Lab source (file:line) |
|---|---|
| NTFS-VAL-DATA-001 | B:252, B:257-258 |
| NTFS-VAL-DATA-002, an unknown case (not controlled) | B:306-335 |
| NTFS-VAL-DATA-003, an unknown case, NTFS-VAL-DATA-008 | B:352-363 (also B:306-318) |
| an unknown case, NTFS-VAL-DATA-009; a removed case (the metadata files in the reserved ...), an unknown case; NTFS-VAL-RECORD-009 | every format, B:869 |
| NTFS-VAL-DATA-004 | B:278-280 |
| an unknown case | B:259 |
| NTFS-VAL-INFO-004 | B:433-449 |
| NTFS-VAL-DATA-007, NTFS-VAL-ATTR-001 | B:415-431, B:345-349 |
| NTFS-VAL-RECORD-008, NTFS-VAL-RECORD-008 | B:428 |
| an unknown case (non-ASCII name only) | B:427 |
| NTFS-VAL-REPARSE-005 | B:654-672, `LabFixtures.Common/Content/DedupContent.cs:9`; recipe `w2025-dedup` |
| NTFS-VAL-ATTR-002 (`$EFS` only) | B:465-487 |
| NTFS-VAL-ATTRLIST-001, NTFS-VAL-ATTRLIST-002, NTFS-VAL-ATTRLIST-003, NTFS-VAL-ATTRLIST-005, NTFS-VAL-ATTRLIST-006; NTFS-VAL-RECORD-006 | B:306-318, B:337-349 |
| an unknown case, NTFS-VAL-RECORD-004, NTFS-VAL-RECORD-007 | B:293-296, B:718-735 |
| NTFS-VAL-COMPRESS-001, NTFS-VAL-COMPRESS-002, an unknown case, NTFS-VAL-COMPRESS-004 | B:374-385 |
| NTFS-VAL-COMPRESS-003, an unknown case | B:388-390 |
| NTFS-VAL-COMPRESS-007, NTFS-VAL-COMPRESS-008 | B:369, B:387 |
| NTFS-VAL-COMPRESS-009, an unknown case | B:391-396 |
| NTFS-VAL-COMPRESS-006 | recipe `w2025-kitchen-512` |
| NTFS-VAL-WOF-001, NTFS-VAL-WOF-003, NTFS-VAL-WOF-002 | B:404-409 (filter attach B:634-639) |
| NTFS-VAL-WOF-004 (incompressible; may stay plain) | B:411-412 |
| an unknown case | recipe `w2025-kitchen-largefrs` |
| NTFS-VAL-MFT-003 (split record not controlled) | recipe `w2025-kitchen-512` |
| NTFS-VAL-MFT-001 (not controlled) | B:285-291 |

Not made by any recipe: NTFS-VAL-DATA-005 (largest offset is 10 MiB, B:356), NTFS-VAL-DATA-006, NTFS-DATA-010; an unknown case, NTFS-VAL-ATTRLIST-004; an unknown case, an unknown case; NTFS-VAL-WOF-003, NTFS-VAL-WOF-005, an unknown case; NTFS-VAL-ATTR-003; NTFS-VAL-RECORD-002, NTFS-VAL-RECORD-003, NTFS-VAL-RECORD-005; NTFS-VAL-MFT-002. NTFS-VAL-COMPRESS-005, an unknown case, NTFS-VAL-ATTRLIST-002, an unknown case, NTFS-VAL-MFT-004, NTFS-VAL-RECORD-001, an unknown case may occur by chance; nothing asks for them.
