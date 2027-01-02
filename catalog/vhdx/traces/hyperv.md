# Trace: Hyper-V as VHDX writer and reader (closed; Windows Server 2025)

Parts tool and reader. No Windows cmdlet was run and no image was dumped. Every claim is `documented` (from the web notes; the pointer names the note section) or `unobserved`.
Pointers to web-only documents cannot be checked by `check-citations.py`. Headings use the keys of `keys.tsv` (`hyper-v:`, `virtdisk:`).
Product notes: [MS-VHDX] applies to Windows 8 to 11 and Windows Server 2012 to 2025; SHOULD and SHOULD NOT are followed, MAY is not followed unless stated. `documented` (ms-vhdx 5)
So a MAY behaviour below is not assumed of Windows.

## tool: New-VHD
- The extension (`.vhdx`) sets the format; without a type switch the disk is dynamic. `documented` (hyperv-cmdlets New-VHD)
- A writer writes the file type identifier at creation; Creator is diagnostic only. `documented` (ms-vhdx 2.2.1) Hyper-V's Creator text, log size, region order and offsets, metadata item order, sequence numbers: `unobserved`.

## hyper-v:-Fixed
- Selects a fixed disk. `documented` (hyperv-cmdlets New-VHD)
- Specification: payload blocks default to state FULLY_PRESENT (6); sector bitmap entries are NOT_PRESENT; LeaveBlockAllocated 1 keeps blocks allocated. `documented` (ms-vhdx 2.5.1.1, 2.5.1.2, 2.6.2.1) The flag, BAT states and block order Hyper-V writes: `unobserved`.

## hyper-v:-Dynamic
- Default type. `documented` (hyperv-cmdlets New-VHD)
- New blocks default to NOT_PRESENT (0); sector bitmap blocks not allocated though their BAT entries exist. `documented` (ms-vhdx 2.5, 2.5.1.1) States and offsets Hyper-V writes: `unobserved`.

## hyper-v:-Differencing
- Needs `-ParentPath`. `documented` (hyperv-cmdlets New-VHD)
- HasParent set; Parent Locator item required, LocatorType B04AEFB7-D19E-4A81-B789-25B8E9445913; `parent_linkage` = parent's DataWriteGuid as lowercase braced GUID; at least one of `relative_path`, `volume_path`, `absolute_win32_path`. `documented` (ms-vhdx 2.6.2.1, 2.6.2.6, 2.6.2.6.3)
- A new child takes the parent's IsVirtualDisk items (size, ID, sector sizes). `documented` (ms-vhdx 2.6.1.2) Parent and child logical sector sizes are equal. `documented` (ms-vhdx 2.6.2.4)
- Which path keys Hyper-V writes, whether it writes `parent_linkage2`, the child's block size: `unobserved`.

## hyper-v:-ParentPath
- `New-VHD`, `Convert-VHD`: the parent of a differencing disk. `Set-VHD`: re-points it. `documented` (hyperv-cmdlets New-VHD, Convert-VHD, Set-VHD)
- On a successful chain open an implementation updates stale path entries. `documented` (ms-vhdx 2.6.2.6.3) What `Set-VHD -ParentPath` rewrites and whether it goes through the log: `unobserved`; metadata updates use the log per the specification. `documented` (ms-vhdx 2.3)

## hyper-v:-SizeBytes
- The virtual size. `documented` (hyperv-cmdlets New-VHD)
- Multiple of the logical sector size, at most 64 TB. `documented` (ms-vhdx 2.6.2.2) virtdisk refuses under 3 MB. `documented` (virtdisk-api CreateVirtualDisk) Cmdlet rounding and messages: `unobserved`.

## hyper-v:-BlockSizeBytes
- Accepted in all `New-VHD` sets and by `Convert-VHD`; no values on the page. `documented` (hyperv-cmdlets New-VHD, Convert-VHD)
- virtdisk V2: multiple of 1 MB from 1 to 256 MB. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Specification: power of 2 from 1 MB to 256 MB. `documented` (ms-vhdx 2.6.2.1)
- What virtdisk or the cmdlet does with a multiple of 1 MB that is no power of 2; the default per type: `unobserved`.

## hyper-v:-LogicalSectorSizeBytes
- 512 or 4096; only dynamic and fixed without source. `documented` (hyperv-cmdlets New-VHD)
- Stored in the Logical Sector Size item; fixes chunk size 2^23 x sector size. `documented` (ms-vhdx 2.6.2.4, 2.4) Default: `unobserved`.

## hyper-v:-PhysicalSectorSizeBytes
- `New-VHD` (dynamic, fixed, differencing): 512 or 4096; `Set-VHD`: VHDX only, detached. `documented` (hyperv-cmdlets New-VHD, Set-VHD)
- Stored in the Physical Sector Size item, a virtual disk item. `documented` (ms-vhdx 2.6.2.5) Default, and which header GUIDs `Set-VHD` changes (a change may break children): `unobserved`; DataWriteGuid changes cover metadata seen through the virtual disk. `documented` (ms-vhdx 2.2.2)

## hyper-v:-SourceDisk
- Copies a physical disk. `documented` (hyperv-cmdlets New-VHD) Block allocation, sector sizes and type taken: `unobserved`.

## tool: Convert-VHD
- New file; extension sets the format; `-VHDType` defaults to the source's; `-ParentPath`, `-BlockSizeBytes`, `-DeleteSource`; not attached. `documented` (hyperv-cmdlets Convert-VHD)
- Whether Virtual Disk ID is kept, which zero blocks become NOT_PRESENT or ZERO, unknown optional items copied: `unobserved`. Unsupported optional regions and items are to be preserved (MAY tolerate). `documented` (ms-vhdx 2.2)

## hyper-v:-Path
- Source of `Convert-VHD`; child of `Merge-VHD`. `documented` (hyperv-cmdlets Convert-VHD, Merge-VHD)

## hyper-v:-DestinationPath
- `Convert-VHD`: the new file. `Merge-VHD`: the ancestor that receives the chain. `documented` (hyperv-cmdlets Convert-VHD, Merge-VHD)

## hyper-v:-VHDType
- Fixed, Dynamic, Differencing; default the source's. `documented` (hyperv-cmdlets Convert-VHD)

## hyper-v:-DeleteSource
- Removes the source. `documented` (hyperv-cmdlets Convert-VHD) No other effect known: `unobserved`.

## tool: Resize-VHD
- VHDX grows or shrinks, not below MinimumSize; `-ToMinimumSize` for VHDX; blocks not reclaimed. `documented` (hyperv-cmdlets Resize-VHD)
- The BAT region holds at least the entries the size needs; DataWriteGuid changes with disk size. `documented` (ms-vhdx 2.5, 2.2.2) Before shrinking the file while the log is in use, the target size goes to a flushed log entry. `documented` (ms-vhdx 2.3.1.1)
- BAT relocation or growth, log content left, what MinimumSize derives from: `unobserved`.

## hyper-v:-ToMinimumSize
- Shrinks to the smallest size, VHDX only. `documented` (hyperv-cmdlets Resize-VHD) Value chosen: `unobserved`.

## tool: Optimize-VHD
- Dynamic and differencing only; `-Mode Quick` is the VHDX default. `documented` (hyperv-cmdlets Optimize-VHD)
- Block states after compaction (ZERO, UNMAPPED, NOT_PRESENT), block moves, file truncation, log content: `unobserved`. Block relocation alone does not change DataWriteGuid. `documented` (ms-vhdx 2.2.2)

## hyper-v:-Mode
- Full (zero scan, read-only attach), Quick, Retrim, Pretrimmed, Prezeroed. `documented` (hyperv-cmdlets Optimize-VHD) Effect of each on the image: `unobserved`.

## tool: Merge-VHD
- Merges the chain upward into the ancestor; the merged files are invalid afterwards; not attached. `documented` (hyperv-cmdlets Merge-VHD)
- The parent's IsVirtualDisk items are replaced by the child's. `documented` (ms-vhdx 2.6.1.2) The new GUID is stored in the parent identifier (`parent_linkage2`) before the parent's write GUID changes. `documented` (ms-vhdx note 12)
- Whether Hyper-V leaves `parent_linkage2` behind, and the states of merged blocks: `unobserved`.

## tool: Set-VHD
- `-ParentPath`, `-LeafPath` (online), `-IgnoreIdMismatch`, `-PhysicalSectorSizeBytes`, `-ResetDiskIdentifier`; detached for the metadata settings. `documented` (hyperv-cmdlets Set-VHD)

## hyper-v:-IgnoreIdMismatch
- Skips the parent/child identifier check, offline, with a data-loss warning. `documented` (hyperv-cmdlets Set-VHD) Whether it rewrites `parent_linkage`: `unobserved`.

## hyper-v:-LeafPath
- Online re-pointing of a leaf. `documented` (hyperv-cmdlets Set-VHD) Effect on file content: `unobserved`.

## hyper-v:-ResetDiskIdentifier
- New page 83 identifier, VHDX only. `documented` (hyperv-cmdlets Set-VHD)
- That this is the Virtual Disk ID item, and which GUIDs change with it: `unobserved`. The item is a virtual disk item. `documented` (ms-vhdx 2.6.2.3)

## hyper-v:-ReadOnly
- `Mount-VHD -ReadOnly`. `documented` (hyperv-cmdlets Mount-VHD)
- A read-only open MAY skip the FileWriteGuid update, and reading a file with a non-empty log needs the replay in memory. `documented` (ms-vhdx 2.2.2, 2.3.3, note 5) Whether Windows leaves a clean or dirty file byte-identical, or refuses a dirty one read-only: `unobserved`.

## hyper-v:-NoDriveLetter
- `Mount-VHD` without drive letters. `documented` (hyperv-cmdlets Mount-VHD)

## virtdisk:BlockSizeInBytes
- V2: multiple of 1 MB, 1 to 256 MB. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:SectorSizeInBytes
- 512 or 4096. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:PhysicalSectorSizeInBytes
- V2 parameter. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Default: `unobserved`.

## virtdisk:MaximumSize
- Multiple of 512; 0 when ParentPath is set; under 3 MB or unaligned refused. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS, CreateVirtualDisk)

## virtdisk:ParentPath
- Creates a differencing disk. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:ResiliencyGuid
- V2 parameter. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Stored form: `unobserved`.

## virtdisk:FULL_PHYSICAL_ALLOCATION
- Flag 0x1: fixed disk. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG)

## virtdisk:DO_NOT_COPY_METADATA_FROM_PARENT
- Flag 0x4: no metadata or block states copied from the parent. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Which items are then missing: `unobserved`.

## virtdisk:SPARSE_FILE
- Flag 0x80. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Effect: `unobserved`.

## virtdisk:PMEM_COMPATIBLE
- Flag 0x100. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Effect: `unobserved`.

## virtdisk:DataAlignment
- Internal (V3/V4). `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Effect: `unobserved`.

## virtdisk:BackingStorageType
- Internal (V3/V4). `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Effect: `unobserved`.

## virtdisk:PmemAddressAbstractionType
- Internal (V3/V4). `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Effect: `unobserved`.

## defaults and limits
| Item | Value | Status |
|---|---|---|
| type | dynamic | `documented` (hyperv-cmdlets New-VHD) |
| block size | 1 to 256 MB | limits `documented` (ms-vhdx 2.6.2.1); default `unobserved` |
| logical and physical sector | 512 or 4096 | `documented` (ms-vhdx 2.6.2.4, 2.6.2.5); defaults `unobserved` |
| size | multiple of the logical sector, at most 64 TB; at least 3 MB through virtdisk | `documented` (ms-vhdx 2.6.2.2; virtdisk-api CreateVirtualDisk) |
| log length | multiple of 1 MB | `documented` (ms-vhdx 2.2.2); default `unobserved` |
| region, table, metadata counts | region entries at most 2047; metadata entries at most 2047, at most 1024 IsUser; item at most 1 MB | `documented` (ms-vhdx 2.2.3.1, 2.6.1.1, 2.6.1.2) |

## reader: file identifier and headers
- Signature `vhdxfile` is validated on load; Creator must not influence behaviour. `documented` (ms-vhdx 2.2.1)
- A header is valid when signature and CRC-32C check; the current one is the only valid one or the one with the larger SequenceNumber; only its data is used; none valid = corrupt. `documented` (ms-vhdx 2.2.2)
- Version must be 1; a nonzero LogVersion is not processed unless LogGuid is zero. `documented` (ms-vhdx 2.2.2)
- Two valid headers with equal SequenceNumber; LogOffset or LogLength not MB-aligned or overlapping; nonzero Reserved (ignored on read by the specification): Windows outcome `unobserved`, except that Reserved is to be ignored. `documented` (ms-vhdx 2.2.2)
- On a writable open: headers are updated first with a new FileWriteGuid, the noncurrent header with SequenceNumber + 1, flushed, then repeated; DataWriteGuid changes only before a user-visible change. `documented` (ms-vhdx 2.2.2.1)

## reader: region table
- Signature `regi`, CRC-32C over 64 KB, EntryCount at most 2047, unique GUIDs, FileOffset at least 1 MB and MB-aligned, Length MB-aligned, no overlaps. `documented` (ms-vhdx 2.2.3)
- A required region that is not understood: refuse to load; an unknown optional one is skipped and kept. `documented` (ms-vhdx 2.2.3.2)
- Fallback to the second table when the first is bad, two tables that differ, a BAT or Metadata entry without Required, and repair of a bad copy: `unobserved`.

## reader: log
- A nonzero LogGuid: replay before any other I/O; an implementation that cannot replay must not open the file; zero LogGuid: never replay. `documented` (ms-vhdx 2.2.2, 2.3.3)
- Only entries with the header's LogGuid count; the newest complete valid sequence (per tail and consecutive numbers) is replayed from its tail; no valid sequence = corrupt, fail. `documented` (ms-vhdx 2.3.2, 2.3.3)
- File shorter than the head entry's FlushedFileOffset: truncated, fail. After replay the file grows to LastFileOffset. `documented` (ms-vhdx 2.3.3)
- Log alignment of 4 KB or smaller must be handled. `documented` (ms-vhdx 2.3.1)
- On open, LogGuid is set to a new nonzero value before old log space is overwritten. `documented` (ms-vhdx 2.2.2)
- Behaviour on read-only attach with a dirty log, on torn entries, on a data sector with wrong sequence halves, and which file changes a replaying open leaves: `unobserved`.

## reader: metadata
- Signature `metadata`, EntryCount at most 2047, unique (ItemId, IsUser), Offset at least 64 KB, inside the region, no overlap, Length at most 1 MB, zero Length with zero Offset = present but empty, more than 1024 IsUser entries invalid. `documented` (ms-vhdx 2.6.1)
- An unknown IsRequired item: fail to load; unknown optional items are kept. `documented` (ms-vhdx 2.6.1.2, 2.2)
- Unsupported sector sizes MAY fail the load; the logical size is exposed as stated. `documented` (ms-vhdx 2.6.2.4, 2.6.2.5)
- A missing known item, a size not a multiple of the sector, a block size out of range, nonzero reserved flag bits: the specification's MUSTs only; Windows outcome `unobserved`.

## reader: BAT and block states
- Entry: state bits 0-2, reserved 3-19, offset in MB 20-63; offsets after the header section, unique and non-overlapping. `documented` (ms-vhdx 2.5.1)
- Fixed or dynamic reads: NOT_PRESENT and UNDEFINED may return anything; ZERO returns zeros; UNMAPPED zeros or prior content; FULLY_PRESENT the data. `documented` (ms-vhdx 2.5.1.1) What Windows actually returns for the free cases: `unobserved`.
- Differencing: NOT_PRESENT looks in the parent (SHOULD, so followed); PARTIALLY_PRESENT consults the sector bitmap; FULLY_PRESENT never does. `documented` (ms-vhdx 2.5.1.1)
- A fixed file with NOT_PRESENT and similar states MAY be accepted (note 6); given the MAY rule, Windows acceptance: `unobserved`. `documented` (ms-vhdx 2.5.1.1 note 6)
- Reserved states 4 and 5, PARTIALLY_PRESENT in a dynamic file, sector bitmap state other than 0 or 6, bitmap entry absent under a PARTIALLY_PRESENT block, offsets past the end or shared: forbidden by the specification (ms-vhdx 2.5.1.1, 2.5.1.2); Windows outcome `unobserved`.
- BAT entry counts and chunk-ratio formulas are images in the document and were reconstructed: `unobserved` against the text. (ms-vhdx 2.5)

## reader: parent chain
- LocatorType must be understood; key and value offsets and lengths above zero; UTF-16LE, unique case-sensitive keys. `documented` (ms-vhdx 2.6.2.6.1, 2.6.2.6.2)
- Order: `relative_path`, `volume_path`, `absolute_win32_path`; the parent's DataWriteGuid must equal `parent_linkage` or `parent_linkage2`. `documented` (ms-vhdx 2.6.2.6.3)
- Parent and child logical sector sizes must match. `documented` (ms-vhdx 2.6.2.4)
- What Windows does on a mismatch, when an earlier path finds a wrong file, with a parent that has a dirty log, with loops and depth: `unobserved`. The id check that `-IgnoreIdMismatch` skips is `documented` (hyperv-cmdlets Set-VHD).

## check: Test-VHD
- True or false for problems that make the disk unusable; chains from the named file onward; checks not listed. `documented` (hyperv-cmdlets Test-VHD)
- No repair cmdlet page (Repair-VHD: 404). `documented` (hyperv-cmdlets) Whether `Test-VHD` replays or writes: `unobserved`.

## check: Get-VHD
- Returns a VirtualHardDisk object; properties not listed. `documented` (hyperv-cmdlets Get-VHD) Values per image: `unobserved`.

## base: hyperv New-VHD -Fixed 64MB
All `unobserved`. Implied: header section as in the dynamic base; a log, BAT and metadata region at MB offsets; all payload blocks allocated with state 6, sector bitmap entries 0; LeaveBlockAllocated 1. File length = 1 MB header + log + BAT + metadata + 64 MB, rounded to whole blocks: `unobserved`.

## base: hyperv New-VHD -Dynamic 64MB
All `unobserved`. Fixed by the documents (ms-vhdx 2.2, 2.2.2, 2.2.3):

| Structure | Offset | Size | Checksum |
|---|---|---|---|
| file type identifier | 0 | 64 KB slot (520 bytes used) | none |
| header 1 | 65,536 | 4 KB | CRC-32C at 4 |
| header 2 | 131,072 | 4 KB | CRC-32C at 4 |
| region table 1 | 196,608 | 64 KB | CRC-32C at 4 |
| region table 2 | 262,144 | 64 KB | CRC-32C at 4 |
| log | MB-aligned, at least 1 MB | multiple of 1 MB | per entry |
| BAT region | MB-aligned | multiple of 1 MB | none |
| metadata region | MB-aligned | multiple of 1 MB; table 64 KB, items from 64 KB | none |

- Order and offsets of the last three, their lengths, and the file length: `unobserved`.
- BAT entries for payload count n = ceil(64 MB / block size) is n + floor((n-1) / chunk ratio), from the reconstructed formula; with 512-byte sectors n is below the ratio for every block size, so the entry count is n. `unobserved` (ms-vhdx 2.5)
- Metadata items expected: File Parameters, Virtual Disk Size, Virtual Disk ID, Logical and Physical Sector Size. `documented` (ms-vhdx 2.6.2)

## base: hyperv New-VHD -Differencing 64MB
All `unobserved`. Implied: the dynamic layout plus HasParent and a Parent Locator item; a differencing BAT has SectorBitmapBlocks x (ChunkRatio + 1) entries (reconstructed, ms-vhdx 2.5), so for 64 MB with 512-byte sectors it is the chunk ratio + 1 entries; sector bitmap block not allocated while no block is partially present. Parent: a named base above.

## base: observation job on corpus-server2025
One dump per base (and per logical sector size); none was made. Record:
- file length, allocated ranges, SHA-256 before and after `Get-VHD`, `Test-VHD`, `Mount-VHD -ReadOnly`; cmdlet line, OS build, `Get-VHD` object, `Test-VHD` result;
- file identifier signature and Creator;
- both headers: SequenceNumber, FileWriteGuid, DataWriteGuid, LogGuid, LogVersion, Version, LogLength, LogOffset, checksum;
- both region tables: checksum, EntryCount, each entry's Guid, FileOffset, Length, Required;
- log: all entries left (header fields, descriptors), also when LogGuid is zero;
- metadata table header and each entry (ItemId, Offset, Length, flags) and item bytes: BlockSize, LeaveBlockAllocated, HasParent, size, ID, sector sizes; parent locator type, keys and values;
- BAT: region offset and length, every entry's state and FileOffsetMB including bitmap entries;
- after writing a known pattern: block allocation order, states, bitmap bit order, header and log changes; after a killed host: the dirty log.
