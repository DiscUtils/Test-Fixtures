# Trace: qemu v11.2.0, VMDK writer and reader

From code at qemu v11.2.0 (`block/vmdk.c`, `qemu-img.c`); nothing was run. "sector" = 512 bytes; integers are little-endian. `block.c`, `block/io.c`, `block/file-*.c` and `qemu-io-cmds.c` are not in the source cache: what depends on them is `unobserved`.

## base: qemu-img create -f vmdk -o subformat=monolithicSparse 64M

One file `x.vmdk`, length 65536 bytes (128 sectors). 64 MiB = 131072 sectors, 1024 grains, 2 grain tables. (qemu:block/vmdk.c:2256 vmdk_init_extent; qemu:block/vmdk.c:2479 vmdk_co_do_create)

Header, sector 0 (qemu:block/vmdk.c:2270-2337):

| offset | size | field | value |
|---|---|---|---|
| 0 | 4 | magic | `KDMV` |
| 4 | 4 | version | 1 |
| 8 | 4 | flags | 0x3 (newline test, redundant GD) |
| 12 | 8 | capacity | 131072 |
| 20 | 8 | grainSize | 128 |
| 28 | 8 | descriptorOffset | 1 |
| 36 | 8 | descriptorSize | 20 |
| 44 | 4 | numGTEsPerGT | 512 |
| 48 | 8 | rgdOffset | 21 |
| 56 | 8 | gdOffset | 30 |
| 64 | 8 | overHead | 128 |
| 72 | 1 | uncleanShutdown (filler) | 0 |
| 73 | 4 | newline test bytes | 0A 20 0D 0A |
| 77 | 2 | compressAlgorithm | 0 |

Layout (qemu:block/vmdk.c:2286-2374):

| sectors | content |
|---|---|
| 1-20 | embedded descriptor (rest zero) |
| 21 | redundant GD, entries 22, 26 |
| 22-25, 26-29 | redundant GT 0, GT 1 (all zero) |
| 30 | GD, entries 31, 35 |
| 31-34, 35-38 | GT 0, GT 1 (all zero) |
| 39-127 | padding up to overHead |

Descriptor text at byte 512, LF line ends, no NUL written by create (qemu:block/vmdk.c:2508-2527, 2663-2682). `CID` is a random 32-bit value in `%x` (1 to 8 digits, no padding):

```
# Disk DescriptorFile
version=1
CID=<hex>
parentCID=ffffffff
createType="monolithicSparse"

# Extent description
RW 131072 SPARSE "x.vmdk"

# The Disk Data Base
#DDB

ddb.virtualHWVersion = "4"
ddb.geometry.cylinders = "130"
ddb.geometry.heads = "16"
ddb.geometry.sectors = "63"
ddb.adapterType = "ide"
ddb.toolsVersion = "2147483647"
```

Cylinders = size / (63 * heads * 512), rounded down (qemu:block/vmdk.c:2671). The extent name is the basename (qemu:block/vmdk.c:2468 vmdk_desc_add_extent).

## base: qemu-img create -f vmdk -o subformat=monolithicFlat 64M

- `x.vmdk`: descriptor only, at byte 0, file truncated to the text length (no padding, no NUL). As the monolithicSparse text, with `createType="monolithicFlat"` and `RW 131072 FLAT "x-flat.vmdk" 0`. (qemu:block/vmdk.c:2560, 2664-2694)
- `x-flat.vmdk`: 67108864 bytes, made by truncate with preallocation off, no header. (qemu:block/vmdk.c:2266-2268; name qemu:block/vmdk.c:2736-2739)

## base: qemu-img create -f vmdk -o subformat=twoGbMaxExtentSparse 64M

- `x.vmdk`: descriptor only, byte 0, truncated to the text length; `createType="twoGbMaxExtentSparse"`, `RW 131072 SPARSE "x-s001.vmdk"`. (qemu:block/vmdk.c:2581-2696)
- `x-s001.vmdk`: 65536 bytes, header and layout identical to the monolithicSparse base (version 1, flags 3, descriptorOffset 1, descriptorSize 20, RGD 21, GD 30, overHead 128). Sectors 1-20 stay **zero**: a header that points at an all-zero descriptor. (qemu:block/vmdk.c:2294-2295, 2638-2650)
- Split size is 2 GiB of guest space per extent; names `x-s%03d.vmdk`. (qemu:block/vmdk.c:2500, 2732-2735)

## base: qemu-img create -f vmdk -o subformat=twoGbMaxExtentFlat 64M

- `x.vmdk`: descriptor only; `createType="twoGbMaxExtentFlat"`, `RW 131072 FLAT "x-f001.vmdk" 0`.
- `x-f001.vmdk`: 67108864 bytes, no header. (qemu:block/vmdk.c:2560, 2732-2735)

## base: qemu-img create -f vmdk -o subformat=streamOptimized 64M

One file, 65536 bytes. No grain, no marker, no footer and **no end-of-stream marker** (create never calls the compressed write that appends it). (qemu:block/vmdk.c:2270-2374, 2208-2233)

Header differences from monolithicSparse: version 3; flags 0x30001 (newline test, compressed, markers; no RGD bit); rgdOffset 0; gdOffset 21; overHead 128; compressAlgorithm 1. (qemu:block/vmdk.c:2272-2307)

| sectors | content |
|---|---|
| 1-20 | embedded descriptor, `createType="streamOptimized"`, `RW 131072 SPARSE "x.vmdk"` |
| 21 | GD, entries 22, 26 |
| 22-25, 26-29 | GT 0, GT 1 (zero) |
| 30-127 | padding |

## qemu-img:subformat

- Default `monolithicSparse`; another value is refused by the enum parse. (qemu:block/vmdk.c:2822-2835; qemu:qapi/block-core.json:5299)
- Size is rounded up to 512. (qemu:block/vmdk.c:2794) The QMP route refuses an unaligned size instead. (qemu:block/vmdk.c:2923)
- Split = twoGb*, flat = *Flat, compressed = streamOptimized. (qemu:block/vmdk.c:2553-2557) Grain size is always 128 sectors, 512 GTEs per GT. (qemu:block/vmdk.c:2285-2286)
- A leftover extent list entry is refused only on the QMP route. (qemu:block/vmdk.c:2653-2661)

## qemu-img:zeroed_grain

- Refused with a flat subformat: "Flat image can't enable zeroed grain". (qemu:block/vmdk.c:2569)
- Sparse: version 2, flags add 0x4 (0x7). With streamOptimized the version stays 3, flags 0x30005. Layout unchanged. (qemu:block/vmdk.c:2272-2282)
- Only sets the header; no GTE 1 exists until a zero write (`## qemu-io write -z`).

## qemu-img:adapter_type

- `ide` (default), `buslogic`, `lsilogic`, `legacyESX`; others refused. (qemu:block/vmdk.c:2808-2820; qemu:qapi/block-core.json:5309)
- Writes `ddb.adapterType`. Any value but ide changes heads from 16 to 255 and so cylinders (64 MiB: 8). (qemu:block/vmdk.c:2548-2552, 2671)
- qemu's reader ignores every `ddb.*` key: no use found in the open or read paths.

## qemu-img:hwversion

- Any string, unchecked, written as `ddb.virtualHWVersion`; default "4". (qemu:block/vmdk.c:2541-2543, 2801-2804, 3178)

## qemu-img:toolsversion

- Any string, unchecked, written as `ddb.toolsVersion`; default "2147483647". (qemu:block/vmdk.c:2544-2546)

## qemu-img:compat6

- Sets `ddb.virtualHWVersion = "6"` and nothing else. Refused together with hwversion: "compat6 cannot be enabled with hwversion set". (qemu:block/vmdk.c:2532-2540)
- The docs call it "a VMDK version 6 image"; the header version field is not changed. (qemu:docs/system/qemu-block-drivers.rst.inc:312)

## qemu-img:backing_file

- Refused with a flat subformat: "Flat image can't have backing file". (qemu:block/vmdk.c:2564) Allowed with the three sparse kinds.
- `backing_fmt` (`-F`) must be `vmdk` when present. (qemu:block/vmdk.c:2782-2788) Whether `-F` is required is decided in `block.c`: unobserved.
- The backing file must probe as vmdk: "Invalid backing file format"; its CID must be readable: "Failed to read parent CID". (qemu:block/vmdk.c:2598-2633)
- Child descriptor: `parentCID=<parent CID>`, and `parentFileNameHint="<string as given>"` on the line after createType (replaces the blank line; an empty line still precedes `# Extent description`). The header is that of a plain child. (qemu:block/vmdk.c:2634-2636, 2508-2518)
- Relative hints are resolved against the child's directory by the block layer: unobserved.

## qemu-img convert -O vmdk

- Grain size and the need for compressed writes come from the target. (qemu:block/vmdk.c:3105 vmdk_co_get_info; qemu:qemu-img.c:2853-2862) streamOptimized therefore compresses without `-c`.
- Plain sparse targets: runs of zeros of at least 8 sectors are not written (`min_sparse` default 8); vmdk reports zero init for sparse extents, so zero areas stay unallocated. Grains are allocated at end of file in write order; the unwritten rest of a grain is zero filled. (qemu:qemu-img.c:2258, 1892-1919, 2098-2103; qemu:block/vmdk.c:2975, 1754-1755)
- streamOptimized: one grain per write; an all-zero grain is skipped (GTE stays 0). (qemu:qemu-img.c:1805-1815, 1903-1905)

Stream file after convert:

| position | content |
|---|---|
| sector 0 | header as in the base (gdOffset 21, not GD_AT_END) |
| sectors 1-20 | descriptor, CID rewritten on the first write |
| sectors 21-29 | GD and both GTs at the front, GTEs filled in place |
| from sector 128 | grain markers {u64 lba, u32 size, zlib stream}, each starting on the next free sector; ascending LBA with default in-order writes |
| last sector | 512 zero bytes (end-of-stream marker) at the file length rounded up to 512 |

No GT, GD or footer markers, no footer. (qemu:block/vmdk.c:1877-1929, 2208-2233; qemu:qemu-img.c:2144-2149) `compress()` gives a zlib (RFC 1950) wrapper. (qemu:block/vmdk.c:1899)
- `-c` on a non-stream target passes the compression check (the driver has a compressed write), writes plain grains, then calls the EOF signal: by code 512 zero bytes are appended to a monolithicSparse file, and a split target would hit `assert(s->num_extents == 1)`. Not run: unobserved. (qemu:block/vmdk.c:2208-2236, 3214; qemu:qemu-img.c:2699-2710, 2144)

## qemu-io write

Grain allocation in a sparse extent (qemu:block/vmdk.c:2095 vmdk_pwritev, 1609 get_cluster_offset):

- Next free sector at open = file length rounded up to a grain (fresh base: 128). (qemu:block/vmdk.c:604) A first 4 KiB write gives a 128 KiB file.
- Order for an unallocated grain: (1) the parts of the grain outside the request (zeros, or the parent's data), (2) the request data, (3) the GTE in GT, (4) the GTE in the redundant GT, (5) flush, (6) once per open, a new random CID in the descriptor. (qemu:block/vmdk.c:1478 get_whole_cluster, 1762-1776, 2161-2187, 1556 vmdk_L2update)
- A crash between steps leaves: a grain with no GTE; GT and RGT differing; data changed with the old CID.
- CID rewrite: reads the descriptor (10240 bytes at byte 512 when embedded; the whole file when separate, over 16 MiB refused), forces its last byte to NUL, overwrites from `CID=`, re-appends from `parentCID` on, writes the buffer back. Lines between CID and parentCID are dropped; a separate descriptor ends with a NUL after the first write (old tail bytes may remain; text is cut if the CID grew). (qemu:block/vmdk.c:356-404)
- A GD entry of 0 returns "unallocated" even for allocating writes; the caller then writes with an unset offset. qemu and VMware bases preallocate GTs; seen only with images that have GD entries 0 (COWD). (qemu:block/vmdk.c:1666-1668, 2125-2163)
- An RGD entry of 0 with the RGD bit set makes step (4) write near byte 0 of the file; no guard. (qemu:block/vmdk.c:1569-1576)
- streamOptimized: only whole, unallocated grains (the last may be short); "Could not write to allocated cluster for streamOptimized"; no markers flag or partial grain gives EINVAL. Data goes at the next free sector, then the GTE. (qemu:block/vmdk.c:1880-1893, 2129-2139)
- seSparse: write refused. (qemu:block/vmdk.c:2118)
- `next free sector >= 2^32` is refused. (qemu:block/vmdk.c:1750)

## qemu-io write -z

- Needs flag 0x4 and a request covering whole grains from a grain boundary; otherwise the driver returns ENOTSUP. A dry run first, then the update. (qemu:block/vmdk.c:2146-2159, 2238-2254, 1451 vmdk_refresh_limits) The fallback to writing zero data is in `block/io.c`: unobserved.
- Writes GTE = 1 in GT and RGT; an allocated grain stays in the file, unreferenced. Already 1: nothing written. CID is updated. (qemu:block/vmdk.c:2150-2156, 2181)
- A later data write to a GTE 1 grain allocates a new grain at the end, filled with zeros, never the parent's data. (qemu:block/vmdk.c:1744-1775, 1492)

## reader: probe

- `KDMV` or `COWD` magic: score 100. (qemu:block/vmdk.c:212-222)
- Else text: lines starting `#` and lines of spaces are skipped; the next line must be `version=1`, `2` or `3` followed by LF or CRLF. A truly empty line (no space) before `version=` gives 0, as does any other first key. (qemu:block/vmdk.c:224-266) Probe buffer size: unobserved (`block.c`).
- With `-f vmdk` no probe line is needed: any file without the magic is read as a descriptor. (qemu:block/vmdk.c:1393-1409)

## reader: open

- The first min(size, 1 MiB - 1) bytes are read; a file under 4 bytes is refused; a longer descriptor is silently cut. (qemu:block/vmdk.c:920-951)
- Sparse magic: the file is its own only extent. **The embedded descriptor is assumed at byte 512**; header descriptorOffset and descriptorSize are not used for CID or parent. (qemu:block/vmdk.c:1395-1400, 319-321, 504-505) createType and extent lines of an embedded descriptor are ignored: createType is reported as `monolithicSparse`, or `streamOptimized` if compressed. (qemu:block/vmdk.c:988-990, 1091-1093)
- After extents: parent hint, then `CID` and `parentCID` must both be found in the 10240 bytes at the descriptor position, else open fails (EINVAL). So a split sparse extent opened by itself (zero descriptor) and a COWD file opened by itself fail. (qemu:block/vmdk.c:1415-1426, 308-354)
- The value is read with `sscanf %x` after `CID` plus one character; `strstr`, case-sensitive, matches anywhere, comments included. (qemu:block/vmdk.c:325-347)

## reader: descriptor parse

- `createType` must be found and be one of `monolithicFlat`, `vmfs`, `vmfsSparse`, `seSparse`, `twoGbMaxExtentSparse`, `twoGbMaxExtentFlat`; else "invalid VMDK image descriptor" or "Unsupported image type". A separate descriptor with `monolithicSparse`, `streamOptimized`, `2GbMaxExtent*`, `fullDevice` and so on is refused. (qemu:block/vmdk.c:1351-1365)
- The value is taken two characters after the key up to the next `"`: assumes `="`; spaces around `=` or a bare value do not work. (qemu:block/vmdk.c:1107-1131)
- No check of signature line, `version`, `encoding`, sections or `ddb`.
- A sparse header with capacity 0 and descriptorOffset non-zero is parsed as a descriptor (same createType list); its desc_offset is then reset to 512. Recursion has no depth limit. (qemu:block/vmdk.c:975-986, 1399)

## reader: extent lines

Pattern: `access sectors type "name" [offset]` with `sscanf`, on every line. (qemu:block/vmdk.c:1187-1198)

- Skipped silently: fewer than four fields, access other than exactly `RW` (so `RDONLY`, `NOACCESS`), `ZERO` lines (no name), sectors <= 0, types other than FLAT, SPARSE, VMFS, VMFSSPARSE, SESPARSE (so VMFSRDM, VMFSRAW). The disk shrinks and later extents move down. (qemu:block/vmdk.c:1199-1221)
- Refused "Invalid extent line": FLAT without a non-negative offset; VMFS with an offset; any other type with a fifth field. (qemu:block/vmdk.c:1201-1213)
- Accepted beyond the text: text after the closing quote that is not a number; a missing closing quote; leading blanks. `sscanf` may take the offset from the next line. Names are at most 511 characters, without `"`.
- No extent left: "Invalid file: no extent lines present". (qemu:block/vmdk.c:1320)
- Name absolute, or relative to the descriptor's directory; missing file fails the open. (qemu:block/vmdk.c:1223-1260)
- FLAT, VMFS: size = the line's sectors, data at offset * 512; the file's length is not checked. (qemu:block/vmdk.c:1263-1276, 1626)
- SPARSE, VMFSSPARSE: treated alike, format chosen by the file's magic ("Image not in VMDK format"). **The line's sector count is ignored**; the extent header's capacity is the size. (qemu:block/vmdk.c:1277-1295, 1134-1150)
- SESPARSE: size = its header capacity. (qemu:block/vmdk.c:1296)
- Guest position = sum of previous extent sizes; extent types may be mixed. (qemu:block/vmdk.c:607-612)

## reader: VMDK4 header

(qemu:block/vmdk.c:954-1104 vmdk_open_vmdk4; 543-617 vmdk_add_extent)

| condition | outcome |
|---|---|
| version > 3 | "Unsupported VMDK version" (0 is accepted) |
| version 3, uncompressed, read-write open | "VMDK version 3 must be read only" |
| numGTEsPerGT > 512 | "L2 table size too big" (smaller, and not a power of 2, accepted) |
| grainSize > 0x200000 | "Invalid granularity" (not a power of 2 accepted) |
| numGTEsPerGT * grainSize = 0 | "L1 entry size is invalid" |
| GD entries = ceil(capacity / coverage) > 32M | "L1 size too big" (the count is a u32, so it can wrap) |
| file sectors < overHead | "File truncated, expecting at least N bytes" |
| GD or RGD not readable | "Could not read l1 (backup) table" |

- compressed = compressAlgorithm == 1 only; flag 0x10000 is ignored, other algorithm values mean uncompressed. markers = flag 0x20000; zero grain = flag 0x4. (qemu:block/vmdk.c:1035, 1089-1097)
- Not checked: newline test bytes and flag 0x1, uncleanShutdown, descriptorSize, GD position against overHead, overlap of structures.
- RGD: loaded when flag 0x2 is set and rgdOffset non-zero; **used only for writes**, never compared or used to read. (qemu:block/vmdk.c:1067-1069, 651-670, 1569)

## reader: footer

- Only when header gdOffset = 0xffffffffffffffff. Three sectors are read at (length of the top image file, in sectors) * 512 - 1536: footer marker, footer header, EOS. (qemu:block/vmdk.c:992-1019)
- Required: footer magic `KDMV`; marker size 0, type 3; EOS val 0, size 0, type 0; else "Invalid footer". The marker's val is not checked. (qemu:block/vmdk.c:1021-1030)
- The footer header replaces the whole first header. (qemu:block/vmdk.c:1032) For an extent listed in a descriptor the offset is taken from the descriptor's length, not the extent's. (qemu:block/vmdk.c:1013)
- GT and GD markers are never looked for.

## reader: COWD

(qemu:block/vmdk.c:682-717 vmdk_open_vmfs_sparse; 65-76)

- Header from byte 4: version, flags, disk_sectors, granularity, gdOffset, numGDEntries, freeSector, geometry. Only disk_sectors, granularity, gdOffset and numGDEntries are used; 4096 GTEs per GT fixed.
- version, flags, freeSector, savedGeneration and uncleanShutdown are not checked; the header's parentFileName is ignored (parent only from the descriptor).
- Refused: granularity 0 or > 0x200000; numGDEntries > 32M; GD unreadable. numGDEntries too small for the capacity: lookups beyond it fail (see sector read).
- GD entry 0 = unallocated; GTE 0 = unallocated; GTE 1 is a sector number (no zero grains).

## reader: seSparse

(qemu:block/vmdk.c:95-131, 719-915)

- Read-only: a read-write open falls back or fails "No write support for seSparse images available".
- Const header (sector 0): magic 0xcafebabe, version 0x0000000200000001, grain 8 sectors, grain table 64 sectors, flags 0, reserved 0, padding zero; each failure is refused by its own message.
- Volatile header at volatile_header_offset: magic 0xcafecafe, padding zero, replay_journal must be 0 ("Image is dirty, Replaying journal not supported"). The journal is not otherwise read.
- GD: 64-bit entries, 0 or high 32 bits 0x10000000 (else read error); GT at grain_tables_offset + index * 64 sectors; 4096 entries. (qemu:block/vmdk.c:1636-1661)
- GTE top nibble: 0 unallocated (whole entry must be 0), 1 unmapped and 2 zero (both read zeros), 3 allocated: n = (bits 48-59) | (bits 0-47 << 12), sector = grains_offset + n * 8; other nibbles are errors. (qemu:block/vmdk.c:1711-1735)

## reader: sector read

(qemu:block/vmdk.c:2012-2082, 1608-1783, 1946-2010)

- The extent is the first whose end is beyond the sector; grain = GD[i] then GT[j] relative to the extent's start. 16 grain tables are cached.
- GD entry 0 or GTE 0: parent data if there is a backing file, else zeros.
- GTE 1: zeros (never the parent) only with flag 0x4; without the flag it is read as data at sector 1.
- A **lookup error** (GD index out of range, GT unreadable, bad seSparse entry) in a plain read is treated like unallocated: parent data or zeros, no error (qemu:block/vmdk.c:2033-2060). Block status returns EIO for the same case (qemu:block/vmdk.c:1835-1836), so convert may report an error.
- GTE or GD entry is not range-checked; behaviour of a read past end of file: unobserved.
- Compressed grain: two grain sizes are read from the GTE's sector; with markers size must be 1 .. 2*grain-12, else EINVAL; **marker lba is not compared**; zlib `uncompress` into one grain; a longer result or a bad or raw-deflate stream gives EINVAL; a shorter result is accepted if it covers the requested bytes. Without the marker flag the zlib data starts at the sector. (qemu:block/vmdk.c:1959-2003)
- get_info gives ENOTSUP when extents differ in type or grain size. (qemu:block/vmdk.c:3098-3117)

## reader: parent and CID

- The hint is the first `parentFileNameHint` in the 10240 bytes at the descriptor position; the name starts 20 characters after the key start (assumes `="`) and ends at the next `"`; no closing quote or an over-long name fails the open. The backing format is forced to vmdk. (qemu:block/vmdk.c:497-539)
- `parentCID=ffffffff` has no special meaning on read: a hint alone gives a parent.
- CID check at the first read of an unallocated grain or first allocation, then remembered: the backing node must be vmdk and its CID equal the child's parentCID, else the request fails (EINVAL on read); allocated and zero grains read without it. Opening and `info` succeed on a mismatch. (qemu:block/vmdk.c:406-432, 1502, 2042-2047)
- A child with a smaller or larger parent: clipping is done by the block layer: unobserved.

## check: qemu-img check -f vmdk

- Any repair request (`-r`) returns ENOTSUP. (qemu:block/vmdk.c:3020-3022)
- Walks the disk grain by grain through the primary GD/GT only. Stops at the first fault with one corruption: "could not find extent", "could not get cluster_offset for sector N", or "cluster offset for sector N points after EOF" (only when the grain's start is at or past the extent file's length). (qemu:block/vmdk.c:3010-3066)
- Not checked: RGD/RGT, grain overlap, a grain cut by end of file, markers or compressed data, CID, descriptor, uncleanShutdown, leaks. Flat extents are one unit each.
- The error return gives exit code 1 rather than 2: by code, to be confirmed by a run. (qemu:qemu-img.c:782-845) A sound image: 0.
