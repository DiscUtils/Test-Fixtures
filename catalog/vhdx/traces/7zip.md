# Trace: 7-Zip 26.07, VHDX reader (`VhdxHandler.cpp`, `HandlerCont.cpp`)

Reader only. All claims come from the source; nothing was run. What the console program prints, its exit codes and its volume callback are not in the cached sources: `unobserved`.

## open: identifier
- Registered for `vhdx` and `avhdx`, signature `vhdxfile`, no global offset. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:2078 REGISTER_ARC_I`)
- The first 512 bytes are read; only the signature is checked. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1156 CHandler::Open3`) `Creator`: UTF-16LE units from offset 8 while in 0x20..0x7F. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1162 CHandler::Open3`)

## headers
- Both headers (64 KiB, 128 KiB; 4 KiB each) must be valid. One bad header refuses the file (stricter than ms-vhdx 2.2.2, which needs one). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1176 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1181 CHandler::Open3`)
- Valid means: signature `head`, CRC-32C of 4 KiB with the field zeroed, `Version` 1, `LogLength` and `LogOffset` multiples of 1 MiB. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:191 CHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:195 CHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:205 CHeader::Parse`)
- `LogVersion` and reserved bytes are ignored. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:200 CHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:212 CHeader::Parse`)
- Current header: the larger `SequenceNumber`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1186 CHandler::Open3`) Equal numbers: accepted if number, log length, log offset and the three GUIDs are equal (Disk2vhd), else refused. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1196 CHandler::Open3`) More lenient than the specification.

## log
- The log is NOT parsed or replayed; the parser is commented out. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:879 CHandler::ParseLog`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1211 CHandler::Open3`)
- `LogLength` non-zero: it counts into the header size and `LogOffset + LogLength` into the physical size. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1203 CHandler::Open3`)
- `LogLength` non-zero and `LogGuid` non-zero: the message `non-empty LOG was not replayed`; the disk opens and is read as it is on disk (stale metadata, BAT and data). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1207 CHandler::Open3`)
- `LogLength` zero: no message whatever `LogGuid` says. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1203 CHandler::Open3`)
- A non-zero `LogGuid` with an empty or invalid log gives the same message (the log is never looked at). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1207 CHandler::Open3`)

## region tables
- 128 KiB at 192 KiB is read (both copies). If the two 64 KiB copies differ: message `Region tables mismatch`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1234 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1237 CHandler::Open3`)
- DEFECT: the loop over "two tables" parses the FIRST copy both times; the second copy is never used. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1243 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1247 CHandler::Open3`) Consequences:
  - copy 1 invalid, copy 2 good: refused; (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1257 CHandler::Open3`)
  - copy 1 good, copy 2 different (damaged or not): opens on copy 1 with `Region tables mismatch` and also `Incorrect region table`, because the first parse zeroed the checksum field in the buffer. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:276 CRegion::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1254 CHandler::Open3`)
- A table: signature `regi`, CRC-32C of 64 KiB, `EntryCount` <= 2047, reserved word zero. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:273 CRegion::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:282 CRegion::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:284 CRegion::Parse`)
- Entry: offset and length multiples of 1 MiB, no 64-bit overflow; no minimum offset, no overlap test. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:239 CRegionEntry::Parse`)
- A second BAT or Metadata entry is refused. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:300 CRegion::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:307 CRegion::Parse`) An unknown region with `Required` non-zero is refused, else ignored. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:314 CRegion::Parse`)
- `Required` is not tested on the BAT and Metadata entries. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:298 CRegion::Parse`)
- Unknown regions count into header size and physical size. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:292 CRegion::Parse`)
- Both BAT and Metadata must exist with length > 0. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1273 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1291 CHandler::Open3`) The whole region length is allocated and read; a length past the file refuses. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1283 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1299 CHandler::Open3`)

## metadata: table and entries
- `metadata` signature, reserved word, `EntryCount` <= 2047, 20 reserved bytes zero. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:477 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:484 CMetaHeader::Parse`)
- Entry: `Offset` 0 or >= 64 KiB; `Length` <= 1 MiB; length 0 needs offset 0; inside the region. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:360 CMetaEntry::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:492 CMetaHeader::Parse`)
- Flag bits above `IsRequired` must be zero, and the two low bits of the second flags word. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:366 CMetaEntry::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:368 CMetaEntry::Parse`)
- Items are matched by GUID alone; `IsUser` and `IsVirtualDisk` are not looked at. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:496 CMetaHeader::Parse`)
- Unknown item: refused if `IsRequired`, else ignored. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:586 CMetaHeader::Parse`)
- `IsRequired` of known items is not checked. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:496 CMetaHeader::Parse`)

## metadata: items
- File Parameters: length 8; block size a power of two 1 MiB..256 MiB; flag bits above `HasParent` zero; duplicate refused. Required. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:498 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:505 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:594 CMetaHeader::Parse`)
- Virtual Disk Size: length 8; duplicate refused; required; above 2^46 refused. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:512 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:598 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:606 CMetaHeader::Parse`)
- DEFECT: the alignment test is `size & sectorSize`, not `size & (sectorSize - 1)`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:600 CMetaHeader::Parse`) So a VALID size that is an odd multiple of the sector size (512 * odd with 512-byte sectors, 4096 * odd with 4096) is refused, and an unaligned size with that bit clear is accepted. A valid-case candidate.
- Logical Sector Size: length 4, 512 or 4096, required, no duplicate. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:528 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:596 CMetaHeader::Parse`)
- Physical Sector Size: length 4, 512 or 4096, optional, no duplicate. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:539 CMetaHeader::Parse`)
- Virtual Disk ID: length 16, optional (the specification requires it), duplicates: last wins. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:521 CMetaHeader::Parse`)
- Parent Locator: length >= 20, no duplicate, reserved word zero, `20 + 12 * count` <= length, keys and values inside the item, even length, no NUL; `LocatorType` is NOT checked. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:550 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:554 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:560 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:572 CMetaHeader::Parse`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:466 GetString16`)

## parent locator keys and flags
- `parent_linkage`: first pair with that key, form `{8-4-4-4-12}` with braces; else treated as undefined. `parent_linkage2` is ignored. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1317 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:121 CGuid::ParseFromFormatedHexString`)
- Paths in order `relative_path`, `volume_path`, `absolute_win32_path`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1328 CHandler::Open3`)
- Messages at open, disk still opens: `HasParent` without locator `Parent locator is not defined`; without linkage `Parent GUID is not defined`; without path `Parent VHDX file name is not defined`; locator without `HasParent` `Unexpected parent locator` (the disk is then read as dynamic or fixed). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1343 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1357 CHandler::Open3`)
- A disk is differencing when `HasParent` is set, whatever the locator says. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:695 CHandler::IsDiff`)

## BAT: size and entries
- Chunk ratio = 2^23 * logical sector size / block size. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:925 CHandler::ParseBat`)
- Entry count: differencing ceil(blocks / ratio) * (ratio + 1); else blocks + floor((blocks - 1) / ratio); it must fit in the BAT region; later entries are not read. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:937 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:950 CHandler::ParseBat`)
- Virtual size 0 (non-differencing) makes that count wrap and refuses the file. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:946 CHandler::ParseBat`)
- Bits 3..19 of every counted entry must be zero. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:966 CHandler::ParseBat`)
- Sector bitmap entry: state 0, or 6 only in a differencing disk with offset non-zero; other states refuse. Offset of a state-0 entry is ignored. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:984 CHandler::ParseBat`)
- Payload states: 6 and 7 need offset non-zero; 7 only in a differencing disk; 0, 1, 2, 3 accept any offset; 4 and 5 (pre-release "unmapped") refuse. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1003 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1014 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1027 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1041 CHandler::ParseBat`)
- A block offset >= 2^62 refuses; offsets are not checked against the file length or the header area. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1055 CHandler::ParseBat`)
- Overlap: blocks in state 6, 7 and present bitmap blocks are marked per MiB; two on one MiB give `BAT overlap` and the disk still opens. Overlap with headers, log, BAT or metadata is not detected. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1063 CHandler::CheckBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1303 CHandler::Open3`)

## BAT: fixed disks
- `LeaveBlockAllocated` changes only the type name and comment: `fixed`, or `fixed-non-cont` when payload blocks are not all state 6 at consecutive offsets (a fixed file with ZERO entries shows this). Reading always goes through the BAT. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:956 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:709 CHandler::AddTypeString`)

## read path: states
- Stops at the virtual size; a read ends at the block end. BAT index = chunk * (ratio + 1) + block within chunk. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1390 CHandler::Read`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1402 CHandler::Read`)
- 6 fully present: from the file. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1414 CHandler::Read`)
- 0 not present: from the parent if differencing, else zeros. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1416 CHandler::Read`)
- 1 undefined, 2 zero, 3 unmapped: ZEROS, also in a differencing disk (no parent read). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1480 CHandler::Read`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1505 CHandler::Read`)
- 7 partially present: by the sector bitmap. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1426 CHandler::Read`)
- File position past the computed physical size: data error. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:794 CHandler::ReadPhy`) A truncated file gives short reads, ending in `Unexpected End`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:812 CHandler::ReadPhy`)

## bitmap
- Bitmap blocks (1 MiB each, one buffer per chunk) are read only when the parent was opened. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1956 CHandler::OpenParent`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1964 CHandler::OpenParent`)
- One bit per logical sector, least significant bit first; index = virtual sector mod 2^23. Set: this file; clear: parent. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1446 CHandler::Read`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1452 CHandler::Read`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1461 CHandler::Read`)
- State 7 whose chunk has no present bitmap block: data error. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1430 CHandler::Read`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1436 CHandler::Read`)
- A present bitmap under state 6 or 0 blocks is not consulted. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1414 CHandler::Read`)

## parent lookup
- A parent is sought only when `HasParent`, a locator, a parsable linkage and at least one path exist. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1837 CHandler::Open2`)
- The paths are tried in order until one OPENS; a leading `.\` is removed; backslashes are not converted (unlike the VHD handler). What the client callback accepts (`..\`, volume and absolute paths, non-Windows) is `unobserved`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1893 CHandler::OpenParent`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1898 CHandler::OpenParent`)
- No path opens, or no callback: `Missing parent VHDX file : <name>`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1859 CHandler::Open2`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1872 CHandler::Open2`) A callback error other than not-found aborts the open. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1906 CHandler::OpenParent`)
- A parent is opened by the VHDX reader only; a VHD parent does not parse. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1926 CHandler::OpenParent`)
- At most 256 levels: `Too many parent levels`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1850 CHandler::Open2`)
- The parent's virtual size, sector size and block size are not compared with the child's. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1814 CHandler::Open2`) A read from a parent that is too short returns nothing: `Unexpected End`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1492 CHandler::Read`)

## parent identity check
- The child's `parent_linkage` must equal the parent's current header `DataWriteGuid`, else the parent is refused. `FileWriteGuid` is not compared for identity. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1816 CHandler::Open2`)
- DEFECT: a refused or unparsable parent leaves NO message: `OpenParent` drops it and returns success, so `Can't parse parent VHDX file` is not added. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1936 CHandler::OpenParent`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1994 CHandler::OpenParent`) The open succeeds with no parent linked and no later path is tried. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1903 CHandler::OpenParent`)
- `Can't parse parent VHDX file : <name>` appears only when a bitmap block of the child cannot be read after the parent opened; the parent stays linked. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1980 CHandler::OpenParent`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1870 CHandler::Open2`)
- Cycle: a parent with the same `FileWriteGuid` and physical size as a descendant gets `Cyclic parent archive was blocked` and no data is served. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1823 CHandler::Open2`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:738 CHandler::AreParentsOK`)
- Incomplete chain: no data stream at all. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:2069 CHandler::GetStream`)

## errors and warnings
- Refusal (`S_FALSE`): identifier, headers, region table, metadata, BAT. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1259 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1286 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1302 CHandler::Open3`)
- All messages go to `kpidError`, joined over the whole chain. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1777 CHandler::GetArchiveProperty`)

## `7zz t`
- One item; the whole virtual disk is read through the stream. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:274 CHandlerImg::Extract`)
- Incomplete or cyclic chain: `Unsupported Method`. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:255 CHandlerImg::Extract`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:297 CHandlerImg::Extract`)
- Read error (`S_FALSE`): `Data Error`; short data: `Unexpected End`. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:286 CHandlerImg::Extract`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:294 CHandlerImg::Extract`)
- A dirty log, region table mismatch or BAT overlap does not change the item result; they show only as archive errors. Console text and exit code: `unobserved`.

## `7zz l -slt`
- Archive properties: ClusterSize (block size), SectorSize (logical), Method, NumVolumes, TotalPhySize, Parent, CreatorApp, Comment, Id; plus PhySize, Error and Name (`<id>.vhdx`). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1521 kArcProps`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1750 CHandler::GetArchiveProperty`)
- Method: `dynamic`, `fixed`, `fixed-non-cont`, or `Differencing -> <root type>` (`?` if the chain is incomplete). (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:702 CHandler::AddTypeString`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1683 CHandler::GetArchiveProperty`)
- Comment, per level: VirtualDiskSize, PhysicalSize, Error, Id, SequenceNumber, LogLength, FileWrite/DataWrite/Log GUIDs (non-zero ones, raw bytes as lower-case hex), HasParent, Fixed, DataContiguous, BlockSize, sector sizes, PackSize, HeadersSize, FreeSpace, parent locator pairs. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1591 CHandler::AddComment`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:147 CGuid::AddHexToString`)
- Item: Size = virtual size; PackSize = blocks in state 6 or 7 * block size, summed over the chain; extension `img`, `mbr`, `gpt` or `ext`. (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:2053 CHandler::GetProperty`) (`7zip:CPP/7zip/Archive/VhdxHandler.cpp:1025 CHandler::ParseBat`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:126 GetImgExt`)
