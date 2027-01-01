# Trace: 7-Zip 26.07, VHD reader (`VhdHandler.cpp`, `HandlerCont.cpp`)

Reader only. All claims come from the source; nothing was run. What the console program prints, its exit codes and its volume callback are not in the cached sources: `unobserved`.

## open: entry, signature and offsets
- Registered as `vhd` with an 11-byte signature (`conectix` and three zero bytes) and the flag `kUseGlobalOffset`, so the handler may be started at a signature position other than 0. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1099 REGISTER_ARC_I`) How the framework searches for that position: `unobserved`.
- The handler reads 512 bytes at the current stream position and parses them as a footer; fewer than 512 bytes available refuses the file. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:372 CHandler::Open3`)
- Valid fixed footer there: the disk is taken to END at that position. `startPos < Current Size` refuses; otherwise the data is the `Current Size` bytes before it. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:379 CHandler::Open3`)
  - A file whose offset 0 holds a valid fixed footer (for example fixed-disk payload that starts with one) is refused at that position, without looking at the end footer. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:382 CHandler::Open3`)
- No valid footer there: the last 512 bytes are parsed. They must be a valid FIXED footer; a dynamic or differencing disk with a bad footer copy at offset 0 is refused (no fallback to the end footer). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:401 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:406 CHandler::Open3`)
- That fallback takes the data as the `Current Size` bytes immediately before the last 512 bytes (`_startOffset = fileSize - (size + 512)`); a shorter file is refused, a longer one is accepted and its leading bytes are skipped. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:409 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:413 CHandler::Open3`)
- A 511-byte footer (old Virtual PC): the last-512 read starts one byte before the cookie, so a fixed disk is not recognised through this path. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:398 CHandler::Open3`) Whether a signature scan reaches another path: `unobserved` (at the cookie only 511 bytes remain, which the 512-byte read at (`7zip:CPP/7zip/Archive/VhdHandler.cpp:375 CHandler::Open3`) refuses).

## footer: fields checked
- Cookie and Features bytes 8..10 by the 11-byte compare; Features low byte must be 2 or 3 (`(p[11] & 0xfe) == 2`). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:109 CFooter::Parse`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:112 CFooter::Parse`)
- File Format Version is NOT checked (more lenient than the specification). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:114 CFooter::Parse`)
- `Current Size` above 2^41 bytes is refused (2 TiB, "relaxed limit"). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:125 CFooter::Parse`) `Original Size`, geometry and alignment of the size to 512 are not checked or used. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:121 CFooter::Parse`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:127 CFooter::Parse`) The virtual size is `Current Size`, never CHS. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:377 CHandler::Open3`)
- Disk Type: below 2 refused; 2 (fixed) needs `Data Offset` = all ones; 3 and 4 need `Data Offset` < 2^42; above 4 refused. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:129 CFooter::Parse`)
- Checksum: one's complement of the byte sum without the checksum field; mismatch refuses. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:94 CheckBlock`)
- Bytes 0x55..511 (reserved) must all be zero, else refused (stricter than a checksum test). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:96 CheckBlock`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:146 CFooter::Parse`)
- `Saved State` (0x54) is only reported; any non-zero value reads as true and the disk is read normally. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:145 CFooter::Parse`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:855 CHandler::GetArchiveProperty`)

## footer choice: copy at 0 against end footer
(dynamic and differencing only)
- The footer used is always the one at offset 0. The end footer is never parsed, only compared byte for byte. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:427 CHandler::Open3`) So a copy that differs in any field wins over the end footer.
- Equal: physical size = whole file, reads are limited to before the end footer, nothing more is checked. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:428 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:533 CHandler::Open3`)
- Different, and the file is shorter than computed end + 512: accepted silently, no message (a truncated file, a missing or 511-byte footer). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:536 CHandler::Open3`)
- Different, footer equal to the copy found at the computed end (trailing data after it): accepted silently. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:544 CHandler::Open3`) How the framework reports the trailing bytes: `unobserved`.
- Computed end = 0x800 and the sector there all zero: the next sector is tried, silently. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:552 CHandler::Open3`)
- Otherwise the message `Can't find footer`; the disk still opens and reads. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:570 CHandler::Open3`) This includes an end footer that is damaged or differs from the copy in a file of the computed length.
- "Computed end" is the largest of: 512, dynamic header end, locator data ends, BAT end rounded up to a sector, and highest BAT entry * 512 + bitmap bytes + block size. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:422 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:438 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:444 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:496 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:528 CHandler::Open3`)

## dynamic header
- Read at the footer's `Data Offset` (any value inside the file; no alignment test), 1024 bytes; unreadable or unparsable refuses the file. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:434 CHandler::Open3`)
- Cookie `cxsparse` (`7zip:CPP/7zip/Archive/VhdHandler.cpp:199 CDynHeader::Parse`); its `Data Offset` must be all ones, else refused (`7zip:CPP/7zip/Archive/VhdHandler.cpp:202 CDynHeader::Parse`); `Header Version` not checked (`7zip:CPP/7zip/Archive/VhdHandler.cpp:205 CDynHeader::Parse`); `Table Offset` unchecked here (`7zip:CPP/7zip/Archive/VhdHandler.cpp:204 CDynHeader::Parse`).
- Block size must be a power of two from 512 KiB to 2 GiB; smaller sizes (for example 4 KiB) are refused. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:213 CDynHeader::Parse`)
- Reserved word at 0x3C must be zero (`7zip:CPP/7zip/Archive/VhdHandler.cpp:224 CDynHeader::Parse`); each of the 8 locator entries needs its reserved word (+0x0C) zero, used or not (`7zip:CPP/7zip/Archive/VhdHandler.cpp:162 CParentLocatorEntry::Parse`); bytes 0x300..1023 must be zero and the checksum (at 0x24) must match (`7zip:CPP/7zip/Archive/VhdHandler.cpp:244 CDynHeader::Parse`).
- `Parent Time Stamp` is not read. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:223 CDynHeader::Parse`) Parent Unicode Name: up to 256 UTF-16BE units, cut at the first NUL. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:231 CDynHeader::Parse`)

## BAT
- `Max Table Entries` >= 2^31 refused. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:475 CHandler::Open3`)
- `Current Size` 0 needs 0 entries. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:477 CHandler::Open3`)
- Otherwise entries must be EXACTLY ceil(Current Size / block size). More entries than the size needs (which other readers accept) or fewer refuses the file. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:485 CHandler::Open3`)
- The BAT is read at `Table Offset`, rounded up to whole sectors, and must lie before the read limit; no alignment test of the offset. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:489 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:510 CHandler::Open3`)
- Only 0xFFFFFFFF means unallocated. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:515 CHandler::Open3`) Entries are not checked at open: no overlap test (two entries to one block, a block over the BAT or headers) and no test against the file length. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:511 CHandler::Open3`)
- Allocation of the BAT is sized by the file's count (up to 2^31 - 1 entries); failure gives an out-of-memory error. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:492 CHandler::Open3`)

## read path
- Reads stop at `Current Size`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:581 CHandler::Read`)
- Fixed: the stream is a plain window of `Current Size` bytes at the start offset. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1088 CHandler::GetStream`)
- Unallocated block: from the parent if one is linked, else zeros. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:629 CHandler::Read`)
- Allocated block: the sector bitmap (ceil(block size / 2 MiB) sectors) is read at entry * 512, the data right after it. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:181 CDynHeader::NumBitMapBytes`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:643 CHandler::Read`) A position past the read limit (the footer) or past the file gives a data error for that read. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:362 CHandler::ReadPhy`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:649 CHandler::Read`)

## bitmap
- One bit per 512-byte sector, most significant bit first. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:657 CHandler::Read`)
- Bit clear, differencing: the sector comes from the parent. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:659 CHandler::Read`) A parent too short for that sector gives a data error. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:663 CHandler::Read`)
- Bit clear, no parent (dynamic): the file's bytes must be all zero; a non-zero byte makes the read a DATA ERROR (`S_FALSE`). 7-Zip neither returns zeros nor the data silently. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:669 CHandler::Read`) A valid-case candidate (writers that leave bits clear over data).
- Bit set: the file's bytes. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:649 CHandler::Read`)
- Bitmap bits past `Current Size` in the last block are never looked at. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:585 CHandler::Read`)

## parent lookup
- Only disk type 4 looks for a parent; locators in a type 3 disk are read but unused. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:948 CHandler::Open2`)
- Only the `W2ru` locator is read; `W2ku`, `Wi2r`, `Wi2k`, `Mac ` and others are ignored. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:450 CHandler::Open3`) It is used only if length <= 1024 and even and the data lies before the read limit; UTF-16LE, cut at NUL, a leading `.\` removed. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:446 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:469 CHandler::Open3`) With several `W2ru` entries the last one wins. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:457 CHandler::Open3`)
- `Platform Data Space` is not read. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:159 CParentLocatorEntry::Parse`)
- Name: the `W2ru` path, else the header's Parent Unicode Name (`7zip:CPP/7zip/Archive/VhdHandler.cpp:951 CHandler::Open2`); if the relative path cannot be opened and the two differ, the Unicode Name is tried (`7zip:CPP/7zip/Archive/VhdHandler.cpp:992 CHandler::Open2`). A name from the header may be a bare file name or a full Windows path; what the client callback accepts is `unobserved`. Backslashes are converted to the OS separator on non-Windows builds. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:905 CHandler::Open2`)
- No open-volume callback: `volume open interface is not implemented`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:966 CHandler::Open2`)
- Not found: `Missing volume`; other failure: `Volume open error` (each followed by `: <name>`). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1019 CHandler::Open2`)
- Parent does not parse as VHD (a VHDX or raw parent too): `Parent volume parsing error`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:929 CHandler::Open2`)
- A name already used (case-insensitive): `cyclic chain to parent volume`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:976 CHandler::Open2`) The first child's own name is not in that list. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1023 CHandler::Open2`)
- 256 levels: `Too many parent volumes`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:960 CHandler::Open2`)
- In all these cases the open succeeds with the message; the chain is incomplete. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1029 CHandler::Open2`) A search for a parent goes on to any depth, each parent parsed as above. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:919 CHandler::Open2`)

## parent identity check
- The child's `Parent Unique ID` must equal the parent's footer `Unique Id` (the footer used, so the copy at 0 for a dynamic parent), else `Different ID in parent volume` and the parent is not linked. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:933 CHandler::Open2`) There is no retry with the other name after a mismatch. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:936 CHandler::Open2`)
- Time stamps, sizes and block sizes of parent and child are not compared. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:933 CHandler::Open2`)
- Incomplete chain: no data stream at all, also for blocks present in the child. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1090 CHandler::GetStream`)
- Messages of a parent's own open (such as `Can't find footer`) stay in the parent's object and are not reported. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:570 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:883 CHandler::GetArchiveProperty`)

## errors and warnings
- Refusal (`S_FALSE`): footer, dynamic header, BAT count, unreadable locator or BAT. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:436 CHandler::Open3`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:456 CHandler::Open3`)
- Messages go to `kpidError` (not `kpidWarning`), one per line: `Can't find footer` and the parent messages above. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:318 CHandler::AddErrorMessage`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:883 CHandler::GetArchiveProperty`)
- No error flags (such as unexpected end) are set; that code is commented out. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:873 CHandler::GetArchiveProperty`)

## `7zz t`
- One item; test mode reads the whole virtual disk through the stream. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:200 CHandlerImg::GetNumberOfItems`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:274 CHandlerImg::Extract`)
- Stream refused (incomplete parent chain): `Unsupported Method` result. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:255 CHandlerImg::Extract`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:297 CHandlerImg::Extract`)
- A read returning `S_FALSE` (bitmap rule, block past the limit or file): `Data Error`. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:294 CHandlerImg::Extract`)
- Fewer bytes than the virtual size without an error: `Unexpected End`. (`7zip:CPP/7zip/Archive/HandlerCont.cpp:286 CHandlerImg::Extract`)
- Otherwise OK, also with a `Can't find footer` message on the archive. Console text and exit code: `unobserved`. No checksum of data exists, so wrong sector contents pass.

## `7zz l -slt`
- Archive properties: Offset, CTime, ClusterSize (not for fixed), Method, NumVolumes (if not 1), TotalPhySize, Parent, CreatorApp, HostOS, Saved State, Id; plus PhySize and Error. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:702 kArcProps`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:857 CHandler::GetArchiveProperty`)
- Method: `Fixed`, `Dynamic`, or `Differencing -> <root type>`, `?` when the chain is incomplete. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:772 CHandler::GetArchiveProperty`)
- Creator: the 4 bytes up to the first non-printable, right-trimmed, plus `major.minor` of the version. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:747 DecodeString`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:823 CHandler::GetArchiveProperty`) Host OS `Wi2k` shows `Windows`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:836 CHandler::GetArchiveProperty`)
- CTime: seconds since 2000-01-01, treated as LOCAL time (the specification says UTC). (`7zip:CPP/7zip/Archive/VhdHandler.cpp:742 VhdTimeToFileTime`)
- Id is the 16 footer bytes in disk order, upper-case hex. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:848 CHandler::GetArchiveProperty`)
- Parent: the names per level; the choice of which name is first uses the top object's flag for every level. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:800 CHandler::GetArchiveProperty`)
- Item: Size = `Current Size`; PackSize = `Current Size` (fixed) or allocated blocks * block size; CTime; extension `img`, or `mbr`, `gpt`, `ext` from the first 8 KiB of the disk. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:1066 CHandler::GetProperty`) (`7zip:CPP/7zip/Archive/VhdHandler.cpp:280 CHandler::GetPackSize`) (`7zip:CPP/7zip/Archive/HandlerCont.cpp:126 GetImgExt`)
- Whether the console opens the inner partition table or file system by itself (`MainSubfile` 0): `unobserved`. (`7zip:CPP/7zip/Archive/VhdHandler.cpp:766 CHandler::GetArchiveProperty`)
