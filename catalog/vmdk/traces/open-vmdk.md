# Trace: open-vmdk v0.3.13, vmdk-convert (streamOptimized writer, sparse reader)

From code only; nothing was run. S = `open-vmdk:vmdk/sparse.c`, M = `open-vmdk:vmdk/mkdisk.c`. Sectors are 512 bytes, integers little-endian. `vmdk-fuse.c` was not traced (not in the brief). It has no checker.

## base: vmdk-convert <raw 64M> out.vmdk
64 MiB = 131072 sectors, 1024 grains of 128 sectors, 2 grain tables of 512 entries (open-vmdk:vmdk/sparse.c:1243 StreamOptimized_Create, open-vmdk:vmdk/sparse.c:285 getGDGT).

| sectors | content |
|---|---|
| 0 | header |
| 1..20 | descriptor (text at the start, rest zero) |
| 21 | grain directory: entries 22, 26 |
| 22..25 | grain table 0 |
| 26..29 | grain table 1 |
| 30.. | compressed grains, each padded to a sector |
| after the last grain | end-of-stream marker, 1 sector of zeros |

File length = (30 + grain sectors + 1) * 512. An all-zero source gives 31 sectors = 15872 bytes. No redundant directory, no GT/GD markers, no footer.

Header (open-vmdk:vmdk/sparse.c:194 setSparseExtentHeader):

| offset | size | field | value |
|---|---|---|---|
| 0 | 4 | magic | `KDMV` |
| 4 | 4 | version | 3 |
| 8 | 4 | flags | 0x00030001 |
| 12 | 8 | capacity | 131072 (source bytes / 512, rounded up) |
| 20 | 8 | grainSize | 128 |
| 28 | 8 | descriptorOffset | 1 |
| 36 | 8 | descriptorSize | 20 |
| 44 | 4 | numGTEsPerGT | 512 |
| 48 | 8 | rgdOffset | 0 |
| 56 | 8 | gdOffset | 21 |
| 64 | 8 | overHead | 30 |
| 72 | 1 | uncleanShutdown | 0 |
| 73 | 4 | newline bytes | 0A 20 0D 0A |
| 77 | 2 | compressAlgorithm | 1 |
| 79 | 433 | pad | 0 |

Write order at close: grains, optional reorder, end marker, directory and tables, descriptor, header with lower-case magic `kdmv`, fsync, final header, fsync (open-vmdk:vmdk/sparse.c:1190 StreamOptimizedClose, open-vmdk:vmdk/sparse.c:796 writeHeaders). A crash therefore leaves zeros or `kdmv` in sector 0.

## base: embedded descriptor
(open-vmdk:vmdk/sparse.c:224 makeDiskDescriptorFile, open-vmdk:vmdk/sparse.c:774 writeDescriptor)
Lines, LF ends, no final newline: `# Disk DescriptorFile`, `version=1`, `encoding="UTF-8"`, `CID=%08x` (random, never ffffffff or fffffffe), `parentCID=ffffffff`, `createType="streamOptimized"`, blank, `# Extent description`, `RW 131072 SPARSE "disk"` (the name is always `disk`, not the output file), blank, `# The Disk Data Base`, `#DDB`, blank, `ddb.longContentID` (3 random words + CID), `ddb.virtualHWVersion = "4"`, `ddb.geometry.cylinders = "9"` (ceil(capacity/16065), at most 65535), `heads = "255"`, `sectors = "63"`, `ddb.adapterType = "lsilogic"`, `ddb.toolsInstallType = "4"`, `ddb.toolsVersion = "2147483647"`. Only the text length is written.

## vmdk-convert:target name
The output is streamOptimized when its name ends `.vmdk` (case-sensitive), else a flat raw file (open-vmdk:vmdk/mkdisk.c:487). The source is tried as sparse first; **any** failure of that opens it as a flat raw file, so a damaged or descriptor-only VMDK is converted byte for byte (open-vmdk:vmdk/mkdisk.c:391). There are no subformat options.

## vmdk-convert:-t
Sets `ddb.toolsVersion`; digits only; exclusive with `-i` and `--get-descriptor` (open-vmdk:vmdk/mkdisk.c:314). Default 2147483647.

## vmdk-convert:-s
`-s`/`--sector-size N` (digits; no value check): non-zero adds `ddb.logicalSectorSize` and `ddb.physicalSectorSize = "N"` before `ddb.adapterType`. Layout stays in 512-byte sectors (open-vmdk:vmdk/sparse.c:224).

## vmdk-convert:-c
Level 0..9, default 9; also `VMDKCONVERT_COMPRESSION_LEVEL` (1..9) (open-vmdk:vmdk/mkdisk.c:269). Passed to `deflateInit`, so grains are zlib streams (open-vmdk:vmdk/sparse.c:618 initGrain). At 0, stored blocks; what zlib emits is `unobserved`.

## vmdk-convert:-n
Compression threads, default the CPU count, also `VMDKCONVERT_NUM_THREADS`; must be > 0. Threads take grains in order but claim output sectors when each finishes compressing, so on-disk grain order can vary from run to run (open-vmdk:vmdk/sparse.c:669 deflateGrainThread).

## vmdk-convert:--noreorder
By default, if the table's sectors are not ascending, grains are rewritten in LBA order into `<out>.reorder.tmp`, which replaces the output before the end marker, tables and header are written (open-vmdk:vmdk/sparse.c:930 reorderGrains, open-vmdk:vmdk/sparse.c:826 rewriteGrains). `--noreorder` keeps completion order: a stream whose grains are out of order. The long form works; `-r` is not in the option string, so it prints usage (open-vmdk:vmdk/mkdisk.c:314; the fetch facts list `-r`).

## check: grain content
(open-vmdk:vmdk/sparse.c:669 deflateGrainThread, open-vmdk:vmdk/sparse.c:453 writeGrain)
- A grain of all zeros is not written; its GTE stays 0 (GTE 1 is never written).
- Marker: 8-byte LBA, 4-byte compressed size, data, zero padding to a sector.
- The last grain of a capacity that is not a multiple of 128 holds only the remaining bytes (it inflates short of 64 KiB).
- The zero test looks only at whole 8-byte words; for a source length not a multiple of 512, a non-zero tail under 8 bytes may be dropped (`unobserved`).

## check: sparse open, header
(open-vmdk:vmdk/sparse.c:1679 Sparse_Open, open-vmdk:vmdk/sparse.c:151 getSparseExtentHeader, open-vmdk:vmdk/sparse.c:285 getGDGT)
A refusal here means "read as flat" (`## vmdk-convert:target name`).
- `KDMV` must be at byte 0, also when a footer exists.
- Refused: version > 3 (0 accepted); any flag of the upper 16 bits other than 16, 17; wrong newline bytes with flag 0; flag 17 without 16.
- `grainSize` a power of 2, 1..128 sectors; `numGTEsPerGT` a power of 2, >= 128. **Accepts more** than the usual 512 and grain > 8.
- `compressAlgorithm` and `uncleanShutdown` are not checked; flag 16 alone selects inflate. Capacity has no limit: GT count is cut to 32 bits and the allocation size is not checked.

## check: footer
(open-vmdk:vmdk/sparse.c:1639 readSparseFooter)
If the sector at (length - 1536) rounded down to 512 has marker size 0 and type 3, and the next has `KDMV`, that copy **replaces** the header, whatever `gdOffset` says. numSectors, the end marker and agreement with the first header are not checked. Without a footer, `gdOffset` all ones leads to a failed read, so the file is read as flat.

## check: grain directory and tables
(open-vmdk:vmdk/sparse.c:1679 Sparse_Open)
- Only `gdOffset` is used; `rgdOffset` never; markers before GT/GD are not required.
- GDE 0: table empty. Any other value, including 1 or one inside the header, is followed unchecked; a short read refuses.

## check: grain read
(open-vmdk:vmdk/sparse.c:1393 SparsePread)
- GTE 0 or 1: zeros (regardless of flag 2); there is no parent.
- Other GTEs are not checked against `overHead`; a short read fails the conversion.
- Compressed: with flag 17 the marker LBA must match; without it the header is a 4-byte size. Size > (grainSize+1)*512 - header is an error. The zlib stream must end (`Z_STREAM_END`) and give at least the bytes of this grain; extra input is ignored.
- Errors appear on access, not at open.

## check: embedded descriptor on read
(open-vmdk:vmdk/sparse.c:1600 getDescriptorFile)
Never parsed for opening: `createType`, CIDs, parent and extent lines are ignored, so a delta or one extent of a split disk converts alone with zeros for missing grains. Offset or size 0, or a short read: a message, and the open still succeeds. Size is not limited.

## vmdk-convert:-i
(open-vmdk:vmdk/mkdisk.c:269 main, open-vmdk:vmdk/sparse.c:1360 SparseNextData)
- Prints `{ "capacity": bytes, "used": bytes }`. Used counts grains whose GTE is non-zero (so zero grains, GTE 1, count). A file that fails the sparse open is reported as flat: capacity = file length.
- `--detailed` (long form only, needs `-i`): header fields after footer override, `grainsOrdered` (GTEs > 1 ascending), `hasFooter`, and `descriptorFile`: `key=value` lines split at LF, quotes stripped, `#` in column 0 skipped, no JSON escaping (open-vmdk:vmdk/mkdisk.c:148 parseDescriptorFile).

## vmdk-convert:--get-descriptor
Long form only; prints the embedded text of a sparse input; error for a flat one (open-vmdk:vmdk/mkdisk.c:269).
