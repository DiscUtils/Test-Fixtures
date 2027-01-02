# Trace: 7-Zip 26.07, VMDK reader

From code only; nothing was run. Z = `7zip:CPP/7zip/Archive/VmdkHandler.cpp`. 7-Zip only reads; it has no checker. "Refuses" = `S_FALSE` from open. Sectors are 512 bytes.

## check: detection and text descriptor
- The handler registers only the signature `KDMV`, extension `vmdk` (7zip:CPP/7zip/Archive/VmdkHandler.cpp:1520 REGISTER_ARC_I). A file without it must start at byte 0 with exactly `# Disk DescriptorFile`, and be at most 1 MiB (7zip:CPP/7zip/Archive/VmdkHandler.cpp:998 Open2). How the archive framework picks this handler for a text file is `unobserved` (not in the cache).
- Extent files need a volume callback; without one the result is `E_NOTIMPL` (7zip:CPP/7zip/Archive/VmdkHandler.cpp:998 Open2).
- `parentCID` non-empty and not `ffffffff` (case-insensitive): the disk is marked unsupported and no data stream is given. The value is compared with its quotes, so a quoted `"ffffffff"` counts as a parent (7zip:CPP/7zip/Archive/VmdkHandler.cpp:292 IsThere_Parent; 7zip:CPP/7zip/Archive/VmdkHandler.cpp:1474 GetStream). The parent is never opened.

## check: descriptor parse
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:292 CDescriptor::Parse, 7zip:CPP/7zip/Archive/VmdkHandler.cpp:215 CExtentInfo::Parse)
- Lines end at LF, CR or NUL; the first NUL ends the descriptor. Only a `#` in column 0 is a comment; empty lines are skipped.
- A line with `=` before any `"` is key=value. Only `CID`, `parentCID`, `createType` are kept (keys case-insensitive, trimmed; values keep their quotes). Every other key is ignored, including `version`.
- Every other non-empty line must parse as an extent, else the parse fails. That includes a line of only blanks and an indented comment without `=`. For a text descriptor this refuses the file; for an embedded one it only raises a headers error.
- Extent line: access word (not validated), sector count (a missing one stays 0; a non-number fails), type word (required). `ZERO`: nothing may follow. Otherwise a quoted file name is required, then an optional start sector; anything after it is ignored. **Accepts more** than the text: any access and type word, tabs and repeated blanks, trailing text.
- Types `FLAT`, `VMFS`, `VMFSRAW` are read as flat; every other non-ZERO type is treated as a sparse file.

## check: extents of a text descriptor
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:998 Open2, 7zip:CPP/7zip/Archive/VmdkHandler.cpp:475 Read)
- Sector count or start sector >= 2^53: refused. Extents are laid end to end in line order; disk size = sum of the counts. `createType` does not steer reading.
- Missing file or empty name: "Missing volume"; the open succeeds and reads of that extent fail as unavailable data.
- Flat extent: no size check; data at `start*512`; a read at or past the end of the file is unavailable data.
- **ZERO extent**: marked OK but has no stream, so the test `!extent.IsOK || !extent.Stream` is taken before the zero fill: reading it fails (unavailable data) instead of giving zeros (7zip:CPP/7zip/Archive/VmdkHandler.cpp:549). By code; run `unobserved`.
- Sparse-type extent shorter than 512 bytes or not starting `KDMV` (so COWD and seSparse): silently left not OK; reads fail as unavailable data.
- Extent header capacity differs from the line's count: headers error (warning). Reading stops at the line's count; past a smaller capacity it is a data error.
- The start sector of a sparse extent is ignored. An embedded descriptor in an extent file does not change the extent layout.

## check: sparse header
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:83 CHeader::Parse, 7zip:CPP/7zip/Archive/VmdkHandler.cpp:1219 Open3)
- Refused: `numGTEsPerGT` != 512; `version` > 3 (0 is accepted); newline bytes wrong when flag bit 0 is set.
- `grainSize` must be a power of 2 from 8 to 2^21 sectors (4 KiB to 1 GiB; the 512 MiB in the fetch facts does not match this test, 7zip:CPP/7zip/Archive/VmdkHandler.cpp:1277).
- `capacity`, `overHead` >= 2^54: refused. Capacity 0 needs no grain directory.
- `descriptorSize` != 0: offset 0 or size > 1024 sectors refused (7zip:CPP/7zip/Archive/VmdkHandler.cpp:1225). With offset 1, the marker flag and 8 zero bytes there: refused (taken for a footer copy).
- Compressed flag (16): needs `compressAlgorithm` <= 1 and the marker flag (17), else unsupported. Flag 16 clear: algorithm must be 0. **Accepts** flag 16 with algorithm 0: grains are then read raw from the GTE sector, so a marker header comes out as data.
- `uncleanShutdown` and `rgdOffset` are not read (the redundant directory is never used). Flags other than 0, 2, 16, 17 are ignored.

## check: footer (gdOffset all ones)
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:1243 Open3)
- The file length must be a multiple of 512 and at least 1536. The last three sectors must be: footer marker (numSectors 1, size 0, type 3), header copy, end-of-stream marker (numSectors 0, size 0, type 0). Anything else refuses.
- The copy must parse and match the first header in flags, version, capacity, grainSize and compressAlgorithm; it then replaces the whole header. The embedded descriptor was already read with the first header.

## check: grain directory and tables
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:1312 Open3)
- Directory entries = ceil(capacity / (512*grainSize)); `gdOffset` 0 with entries: refused. All tables are loaded at open; a short read refuses.
- With flag 17: the sector before `gdOffset` must be a GD marker (type 2, size 0, numSectors = directory sectors), and the sector before every table a GT marker (type 1, size 0, numSectors 4); else refused (7zip:CPP/7zip/Archive/VmdkHandler.cpp:1321, 1380). So a stream with the directory at the front and no markers (open-vmdk, and qemu per the fetch facts) is refused; run `unobserved`.
- GDE 0, or 1 when flag 2 is set: table absent. GDE values are not checked against `overHead`.
- Every non-empty GTE of every loaded table (also past capacity) below `overHead`: the whole open is refused (7zip:CPP/7zip/Archive/VmdkHandler.cpp:1404). GTEs past the end of file are not checked at open.
- Allocation for a huge capacity is taken from the header unchecked; the result is `unobserved`.

## check: zero and unallocated grains
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:475 Read)
- GTE 0 or absent table: zeros. GTE 1 with flag 2: zeros. GTE 1 without flag 2 is sector 1, which is below `overHead` (when `overHead` > 1) and refuses the open.
- Uncompressed grain past the end of file: unavailable data.

## check: compressed grains
(7zip:CPP/7zip/Archive/VmdkHandler.cpp:475 Read, 7zip:CPP/7zip/Archive/VmdkHandler.cpp:652)
- The marker LBA must equal the grain's first sector within the extent, else error. A `size` over 2^31, or a rounded marker+data larger than twice the largest grain, is an error; a short read is an error.
- The data must be a zlib (RFC 1950) stream, not raw deflate: header check (7zip:CPP/7zip/Compress/ZlibDecoder.h:48 IsZlib) and Adler-32 check (7zip:CPP/7zip/Compress/ZlibDecoder.cpp:107). It must inflate to exactly a full grain and consume exactly `size` bytes, else data error. A last partial grain stored short (as open-vmdk writes it) therefore gives a data error; run `unobserved`.
- Errors are given on access, not at open. The end-of-stream marker is not required when the directory is at the front.
