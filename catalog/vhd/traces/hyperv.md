# Trace: Hyper-V as VHD writer and reader (closed; Windows Server 2025)

Parts tool and reader. No Windows cmdlet was run and no image was dumped. Every claim is `documented` (from the web notes; the pointer names the note section) or `unobserved`.
Pointers to web-only documents cannot be checked by `check-citations.py`. Headings use the keys of `keys.tsv` (`hyperv:`, `virtdisk:`).

## tool: New-VHD
- The file extension (`.vhd`) sets the format; without a type switch the disk is dynamic. `documented` (hyperv-cmdlets New-VHD)
- Writer order, preallocation, creator application, creator version, creator host OS and time stamp: `unobserved`.

## hyperv:-Fixed
- Selects a fixed disk. `documented` (hyperv-cmdlets New-VHD)
- Specification layout: disk data followed by one 512-byte footer, no copy; file size = disk size + 512; footer Data Offset is all ones. `documented` (vhd-spec Fixed Hard Disk Image, Data Offset)
- virtdisk allows a fixed VHD only the default block size. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Whether `New-VHD -Fixed -BlockSizeBytes` is refused or ignored: `unobserved`.
- Content of the data area and whether the file is sparse or zeroed: `unobserved`.

## hyperv:-Dynamic
- Default type. `documented` (hyperv-cmdlets New-VHD)
- Specification layout: footer copy at 0, 1024-byte dynamic header, BAT, blocks, footer at end. `documented` (vhd-spec Dynamic Hard Disk Image)
- Unused BAT entries are 0xFFFFFFFF; unallocated blocks read as zero. `documented` (vhd-spec Block Allocation Table and Data Blocks)
- What Hyper-V places where, BAT size beyond need, block allocation order and alignment: `unobserved`.

## hyperv:-Differencing
- Needs `-ParentPath`. `documented` (hyperv-cmdlets New-VHD)
- Specification: same layout as dynamic with parent identity (Parent Unique ID, time stamp, Unicode name) and locator entries. `documented` (vhd-spec Dynamic Disk Header Field Descriptions, Parent Locator Entries)
- A writer SHOULD store both `W2ku` (absolute) and `W2ru` (relative) locators. `documented` (vhd-spec Implementing a Differencing Hard Disk) Which locators Hyper-V writes, their order, Platform Data Space unit and offsets: `unobserved`.
- virtdisk: MaximumSize is 0 when ParentPath is set, so the size comes from the parent. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)
- A parent of another format or another sector size being refused: `unobserved`.

## hyperv:-ParentPath
- `New-VHD`, `Convert-VHD`: names the parent of a differencing disk. `Set-VHD`: re-points an existing differencing disk. `documented` (hyperv-cmdlets New-VHD, Convert-VHD, Set-VHD)
- Which fields `Set-VHD -ParentPath` rewrites (locators, parent name, parent time stamp, checksum): `unobserved`. It refuses a parent whose identity differs unless `-IgnoreIdMismatch`: `documented` (hyperv-cmdlets Set-VHD, "skip the parent/child id check").

## hyperv:-SizeBytes
- The virtual size. `documented` (hyperv-cmdlets New-VHD)
- Minimum 3 MB for all types; dynamic and differencing at most 2,040 GB; not sector-aligned refused. `documented` (virtdisk-api about-vhd, CreateVirtualDisk) The cmdlet's own messages, rounding and fixed-disk maximum: `unobserved`.
- The specification: ATA limits a disk to 127 GB; Current Size is the guest size, Original Size informational, geometry derived from Current Size. `documented` (vhd-spec Dynamic Hard Disk Image, Original Size, Current Size, CHS)

## hyperv:-BlockSizeBytes
- Accepted in all `New-VHD` parameter sets, including differencing, and by `Convert-VHD`; the cmdlet page gives no values. `documented` (hyperv-cmdlets New-VHD, Convert-VHD)
- virtdisk V1: 0 (= 2 MB), 512 KB or 2 MB. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Cmdlet default and refusal of other values: `unobserved`.
- Specification: default 2 MB, power-of-two sectors; only 512 KB and 2 MB tested by Microsoft. `documented` (vhd-spec Block Size)
- Whether a differencing child inherits the parent's block size: `unobserved`.

## hyperv:-LogicalSectorSizeBytes
- 512 or 4096, only for dynamic and fixed without source. `documented` (hyperv-cmdlets New-VHD)
- A VHD sector is always 512 bytes. `documented` (vhd-spec Introduction) virtdisk V1 sector size is 512. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS) Refusal of 4096 on `.vhd`: `unobserved`.

## hyperv:-PhysicalSectorSizeBytes
- `New-VHD` (dynamic, fixed, differencing): 512 or 4096. `Set-VHD`: VHDX only, detached. `documented` (hyperv-cmdlets New-VHD, Set-VHD)
- VHD has no field for it. `documented` (vhd-spec Layout) What `New-VHD` does with it on `.vhd`: `unobserved`.

## hyperv:-SourceDisk
- Copies a physical disk into the new virtual disk. `documented` (hyperv-cmdlets New-VHD)
- What is allocated (all blocks or non-zero only), size rounding, block size and sector size taken: `unobserved`.

## tool: Convert-VHD
- Makes a new file: extension of the destination sets the format; `-VHDType` defaults to the source's type; options `-ParentPath`, `-BlockSizeBytes`, `-DeleteSource`; the source must not be attached. `documented` (hyperv-cmdlets Convert-VHD)
- Whether Unique Id, time stamp and creator fields are copied or new; which zero blocks are skipped: `unobserved`.

## hyperv:-Path
- Source of `Convert-VHD`; the child of `Merge-VHD`. `documented` (hyperv-cmdlets Convert-VHD, Merge-VHD)

## hyperv:-DestinationPath
- `Convert-VHD`: new file. `Merge-VHD`: an ancestor that receives the chain. `documented` (hyperv-cmdlets Convert-VHD, Merge-VHD)

## hyperv:-VHDType
- Fixed, Dynamic or Differencing; default the source's. `documented` (hyperv-cmdlets Convert-VHD)

## hyperv:-DeleteSource
- Removes the source after conversion. `documented` (hyperv-cmdlets Convert-VHD) No effect on the written image beyond that: `unobserved`.

## tool: Resize-VHD
- A VHD can only grow (shrink is VHDX only); blocks are not reclaimed. `documented` (hyperv-cmdlets Resize-VHD)
- What changes on disk (Current Size, geometry, Original Size, Max Table Entries, BAT moved or preallocated, footer moved, fixed file extended): `unobserved`. Specification: Current Size may change by resize. `documented` (vhd-spec Current Size)
- Resizing a disk in saved state: the specification forbids compaction and expansion. `documented` (vhd-spec Saved State) Whether Hyper-V refuses: `unobserved`.

## tool: Optimize-VHD
- Dynamic and differencing only; `-Mode Full` is the VHD default (zero scan, read-only attach). `documented` (hyperv-cmdlets Optimize-VHD)
- Which blocks become 0xFFFFFFFF, how blocks move, bitmap changes: `unobserved`. Saved state forbids compaction. `documented` (vhd-spec Saved State)

## hyperv:-Mode
- Full, Quick, Retrim, Pretrimmed, Prezeroed. `documented` (hyperv-cmdlets Optimize-VHD) Effect of each mode on a VHD: `unobserved`.

## tool: Merge-VHD
- Merges the chain upward from `-Path` into the ancestor `-DestinationPath`; the merged files are invalid afterwards; none may be attached. `documented` (hyperv-cmdlets Merge-VHD)
- Destination's Unique Id and time stamp after the merge, sector-wise bitmap handling, effect on siblings: `unobserved`. A modified parent invalidates other children. `documented` (vhd-spec Modification of Parent Hard Disk Image)

## tool: Set-VHD
- Options: `-ParentPath`, `-LeafPath` (online), `-IgnoreIdMismatch`, `-PhysicalSectorSizeBytes`, `-ResetDiskIdentifier`; the last two are VHDX only. `documented` (hyperv-cmdlets Set-VHD)

## hyperv:-IgnoreIdMismatch
- With `Set-VHD -ParentPath`: skips the parent/child identifier check, offline, with a data-loss warning. `documented` (hyperv-cmdlets Set-VHD)
- Whether it writes the new parent's Unique Id and time stamp into the child: `unobserved`.

## hyperv:-LeafPath
- `Set-VHD` online re-pointing of a leaf. `documented` (hyperv-cmdlets Set-VHD) Not relevant to file content beyond `-ParentPath`: `unobserved`.

## hyperv:-ResetDiskIdentifier
- New page 83 identifier, VHDX only. `documented` (hyperv-cmdlets Set-VHD) Refusal on a VHD: `unobserved`. No key in this catalog's `keys.tsv`.

## hyperv:-ReadOnly
- `Mount-VHD -ReadOnly` attaches read-only. `documented` (hyperv-cmdlets Mount-VHD)
- Whether a read-only attach writes anything to the file (footer, Saved State, time stamp): `unobserved`. Proof by hash of the file before and after is needed.

## hyperv:-NoDriveLetter
- `Mount-VHD` without drive letters. `documented` (hyperv-cmdlets Mount-VHD)

## virtdisk:BlockSizeInBytes
- V1: 0 (= 2 MB), 512 KB, 2 MB; fixed VHD only the default. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:SectorSizeInBytes
- V1: 512. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:MaximumSize
- Multiple of 512; 0 when ParentPath is set; under 3 MB or unaligned refused. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS, CreateVirtualDisk)

## virtdisk:ParentPath
- Creates a differencing disk. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS)

## virtdisk:FULL_PHYSICAL_ALLOCATION
- Flag 0x1: makes a fixed disk. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG)

## virtdisk:DO_NOT_COPY_METADATA_FROM_PARENT
- Flag 0x4: no metadata or block states copied from the parent. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Effect on a VHD: `unobserved`.

## virtdisk:SPARSE_FILE
- Flag 0x80. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Effect on the image: `unobserved`.

## virtdisk:PMEM_COMPATIBLE
- Flag 0x100. `documented` (virtdisk-api CREATE_VIRTUAL_DISK_FLAG) Effect on a VHD: `unobserved`.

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
| block size | 2 MB (virtdisk 0; specification default) | `documented` (virtdisk-api CREATE_VIRTUAL_DISK_PARAMETERS; vhd-spec Block Size); cmdlet default `unobserved` |
| sector size | 512 | `documented` (vhd-spec Introduction) |
| minimum size | 3 MB | `documented` (virtdisk-api CreateVirtualDisk) |
| maximum, dynamic and differencing | 2,040 GB | `documented` (virtdisk-api about-vhd) |
| maximum, fixed | | `unobserved` |

## reader: opening and footer
- Cookie `conectix`, File Format Version 0x00010000, Features bit 1 set: the specification requires them. `documented` (vhd-spec Cookie, File Format Version, Features) Whether Windows refuses a file that breaks each: `unobserved`.
- Bad footer checksum: use the copy at the start of the file; both bad: corrupt (SHOULD). `documented` (vhd-spec Checksum) Whether Windows falls back, and whether it repairs the end footer on a writable open: `unobserved`.
- A fixed disk has no copy, so a bad footer leaves nothing to fall back on. `documented` (vhd-spec Fixed Hard Disk Image)
- Files older than Virtual PC 2004 may have a 511-byte footer. `documented` (vhd-spec Hard Disk Footer Format) Windows acceptance: `unobserved`.
- End footer and copy that both check but differ; a missing footer (truncated file): `unobserved`.
- Disk types 1, 5, 6 are reserved and deprecated, 0 is none. `documented` (vhd-spec Disk Type) What Windows does with them: `unobserved`.
- Which size Windows exposes (Current Size or CHS geometry) for each creator application: `unobserved`; the specification calls Current Size the guest's size. `documented` (vhd-spec Current Size)

## reader: dynamic header and BAT
- Bad dynamic header checksum: file corrupt. `documented` (vhd-spec Dynamic Disk Header Field Descriptions) Windows outcome: `unobserved`.
- Cookie `cxsparse`, Header Version 0x00010000, Data Offset all ones: required by the specification. `documented` (vhd-spec Dynamic Disk Header) Checks by Windows: `unobserved`.
- Max Table Entries larger or smaller than size / block size; block size not a power of two or other than 512 KB and 2 MB; BAT entries beyond the file, overlapping each other or the metadata: `unobserved`. These are guard candidates.
- A block maps as BAT[block] x 512 + bitmap sectors + sector in block; 0xFFFFFFFF reads as zero. `documented` (vhd-spec Mapping a Disk Sector to a Sector in the Block)

## reader: sector bitmap
- Dynamic: bit 0 sectors were never written and read as zeros. `documented` (vhd-spec Block Allocation Table and Data Blocks) Whether Windows honours a 0 bit over non-zero data in a dynamic disk or returns the data: `unobserved`.
- Differencing: 1 = from this file, 0 = from the parent, sector by sector. `documented` (vhd-spec Read Operation for a Differencing Hard Disk)
- Bit order within a bitmap byte is not stated in the notes. `unobserved`

## reader: parent chain
- Parent is identified by Unique Id and name; the reader SHOULD check Unique Id and modification time. `documented` (vhd-spec Identification of the Parent Hard Disk Image)
- A modified parent invalidates the child; no error is named. `documented` (vhd-spec Modification of Parent Hard Disk Image)
- Platform codes: W2ru, W2ku (current), Wi2r, Wi2k (deprecated), Mac, MacX. `documented` (vhd-spec Parent Locator Entries)
- Which locator Windows tries first, the fallback to Parent Unicode Name, what it does on a Unique Id or time stamp mismatch, chain depth limit, loops, self-reference: `unobserved`.
- Windows refuses a mismatching parent until re-pointed with `-IgnoreIdMismatch`: `documented` only as the existence of that check (hyperv-cmdlets Set-VHD); where it is applied: `unobserved`.

## reader: saved state
- Saved State 1: no compaction or expansion. `documented` (vhd-spec Saved State) Whether Windows refuses to attach, attaches read-only or ignores it: `unobserved`.

## check: Test-VHD
- Returns true or false for problems that make the disk unusable; for a chain, tests from the named file onward; the checks are not listed. `documented` (hyperv-cmdlets Test-VHD)
- No repair cmdlet page exists (Repair-VHD: 404). `documented` (hyperv-cmdlets) What it checks and whether it writes: `unobserved`.

## check: Get-VHD
- Returns a VirtualHardDisk object; its properties are not listed on the page. `documented` (hyperv-cmdlets Get-VHD) Reported size, block size and sector sizes per image: `unobserved`.

## base: hyperv New-VHD -Fixed 64MB
All `unobserved` for Hyper-V. Layout the documents imply (vhd-spec Fixed Hard Disk Image):

| Structure | Offset | Size |
|---|---|---|
| data | 0 | 67,108,864 |
| footer | 67,108,864 | 512 |

File length 67,109,376.

## base: hyperv New-VHD -Dynamic 64MB
All `unobserved` for Hyper-V. Minimal layout the documents imply with 2 MB blocks and no blocks allocated (vhd-spec Layout, Block Size); the real offsets, padding and BAT size may differ.

| Structure | Offset | Size | Checksum |
|---|---|---|---|
| footer copy | 0 | 512 | footer checksum at 64 |
| dynamic header | 512 | 1024 | at 36 |
| BAT, 32 entries of 0xFFFFFFFF | 1536 | 128, padded to 512 | none |
| footer | 2048 | 512 | at 64 |

- File length 2560 in this minimal form.
- Geometry from the specification's CHS rule for 131,072 sectors: 963 cylinders, 8 heads, 17 sectors per track (67,055,616 bytes, below Current Size); derived from a paraphrase, `unobserved`. (vhd-spec CHS Calculation)
- Current Size 67,108,864, Disk Type 3, Data Offset 512.

## base: hyperv New-VHD -Differencing 64MB
All `unobserved`. Implied: as the dynamic base with Disk Type 4, Parent Unique ID, Parent Time Stamp, Parent Unicode Name and one or more locator entries (vhd-spec Parent Locator Entries), with locator data sectors somewhere after the dynamic header. Offsets, number of locators and file length: `unobserved`. The parent is a named base (`-Fixed` or `-Dynamic` above).

## base: observation job on corpus-server2025
Each base needs one dump. None was made. Record for each file (parent and child for differencing):
- file length, sparse or allocated ranges, SHA-256 before and after `Get-VHD`, `Test-VHD` and `Mount-VHD -ReadOnly`;
- cmdlet line, OS build, `Get-VHD` object, `Test-VHD` result;
- footer at end and copy at 0: all fields of the footer table (offsets 0 to 84), raw 512 bytes, computed checksum;
- dynamic header: all fields at 0 to 1023, raw bytes, computed checksum;
- BAT: offset, entry count, bytes reserved, every non-0xFFFFFFFF entry;
- locator entries: platform code, data space, data length, data offset, and the raw locator data; parent name bytes (byte order);
- after writing a known pattern: allocation order, block offsets and alignment, bitmap bytes (bit order), footer position.
