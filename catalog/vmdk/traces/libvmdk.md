# Reader trace: libvmdk 20260714 (libvmdk, vmdkinfo, vmdkmount)

Pointers: `libvmdk:<path>:<line>`; short names below are files under `libvmdk/libvmdk/` (`df` = libvmdk_descriptor_file.c, `ev` = libvmdk_extent_values.c, `ef` = libvmdk_extent_file.c, `h` = libvmdk_handle.c, `et` = libvmdk_extent_table.c, `gg` = libvmdk_grain_group.c, `gd` = libvmdk_grain_data.c). There is no checker or repair; everything is read-only (h:1255-1260). "Refused" = the call fails. **Valid?** marks a place where the reader accepts more than the spec says (candidate valid case); **Guard?** marks an unchecked value.

## check: file type detection
- First 32 bytes must be readable, so a shorter file is an error (libvmdk:libvmdk/libvmdk_handle.c:2779-2795). `COWD` and `KDMV` are matched at offset 0; a text descriptor is tried only if byte 0 is `#`, within the first 2048 bytes (libvmdk:libvmdk/libvmdk_handle.c:2797-2881). A descriptor starting with a blank line or a BOM is refused.
- A `COWD` file opened directly is refused; only `KDMV` and descriptor files are opened. COWD is readable only as an extent (libvmdk:libvmdk/libvmdk_handle.c:2236-2238).
- A `KDMV` file needs an embedded descriptor: with descriptorSize 0 there is no descriptor and open fails, so a split `-s001` extent cannot be opened alone (libvmdk:libvmdk/libvmdk_handle.c:2144, 2248). The embedded read uses the header at offset 0; a short descriptor read is refused (libvmdk:libvmdk/libvmdk_extent_file.c:1354-1361).

## check: descriptor signature and header
- Before the signature only empty and `#` lines; the signature `# Disk DescriptorFile` is compared without case, after trimming whitespace (libvmdk:libvmdk/libvmdk_descriptor_file.c:506-570). **Valid?** case, leading blanks.
- Header ends at a line equal (without case) to `# Extent description`; lines without a value are skipped (libvmdk:libvmdk/libvmdk_descriptor_file.c:719-814).
- Keys are case-insensitive; unknown keys are ignored; a repeated key wins last (libvmdk:libvmdk/libvmdk_descriptor_file.c:843-1329). `=` is optional (`key value` works), spaces around it allowed, quotes `"` or `'` optional (libvmdk:libvmdk/libvmdk_descriptor_file.c:743-839). **Valid?**
- A quoted value with no closing quote loses its last character (libvmdk:libvmdk/libvmdk_descriptor_file.c:823-839). **Guard?**
- `CID`, `parentCID`: hex, no `0x`, at most 32 bits (libvmdk:libvmdk/libvmdk_descriptor_file.c:845-890, 1010-1053). `version`: any decimal up to INT_MAX, never tested against 1..3 (libvmdk:libvmdk/libvmdk_descriptor_file.c:892-934). A missing `version` or `CID` is not refused (no test in df:580-1355).
- `encoding`: `GBK`, `Big5`, `UTF-8`, `Shift_JIS` (case-sensitive) or a Windows codepage name; used for file names (libvmdk:libvmdk/libvmdk_descriptor_file.c:941-1000).

## check: createType
- Compared without case. Known: `vmfs`, `custom`, `vmfsRaw`, `vmfsRDM`, `vmfsRawDeviceMap`, `vmfsRDMP`, `vmfsPassthroughRawDeviceMap`, `vmfsThin`, `vmfsSparse`, `fullDevice`, `partitionedDevice`, `monolithicFlat`, `monolithicSparse`, `streamOptimized`, `vmfsPreallocated`, `vmfsEagerZeroedThick`, `2GbMaxExtentFlat`/`Sparse`, `twoGbMaxExtentFlat`/`Sparse` (libvmdk:libvmdk/libvmdk_descriptor_file.c:1072-1245). Any other value leaves the type unknown, not an error at parse time. **Valid?**
- Extent data opens only for the flat, sparse, stream and vmfs/vmfsSparse/vmfsThin types. `custom`, device types, raw and RDM types and unknown are refused (libvmdk:libvmdk/libvmdk_extent_table.c:1736-1750). `vmdkinfo` still prints them.

## check: extent description lines
- The section must follow the header directly, and a `# The Disk Data Base` (or `# Change Tracking File` then it) section must follow, else open fails (libvmdk:libvmdk/libvmdk_descriptor_file.c:1498-1510, 1612-1631, 2249-2262). Empty lines are skipped; any other line, a `#` comment included, is parsed as an extent and refused (libvmdk:libvmdk/libvmdk_descriptor_file.c:1634-1656).
- Line of at least 10 bytes with its end; the part before the first quote is split on single spaces into exactly 3 fields, so tabs or double spaces are refused (libvmdk:libvmdk/libvmdk_extent_values.c:206-330).
- Access `RW`, `RDONLY`, `NOACCESS` (case-sensitive); stored, not enforced on read (libvmdk:libvmdk/libvmdk_extent_values.c:373-400). Size: decimal sectors (libvmdk:libvmdk/libvmdk_extent_values.c:446-474).
- Types `FLAT`, `VMFS`, `ZERO`, `SPARSE`, `VMFSRAW`, `VMFSRDM`, `VMFSSPARSE`, case-sensitive; anything else, `SESPARSE` included, refuses the whole descriptor (libvmdk:libvmdk/libvmdk_extent_values.c:514-575).
- File name: required except for `ZERO`; runs from the first quote to the last quote, so it may contain spaces and quotes; `""` is refused (libvmdk:libvmdk/libvmdk_extent_values.c:240-291, 594-615). An unquoted name is refused. Offset (sectors) is optional for every type; further fields are ignored (libvmdk:libvmdk/libvmdk_extent_values.c:671-769). **Valid?**
- Media size = sum of the extent sizes (libvmdk:libvmdk/libvmdk_descriptor_file.c:1669).

## check: change tracking and disk database sections
- `# Change Tracking File`: `changeTrackPath` is recognised and ignored; no CBT file is read (libvmdk:libvmdk/libvmdk_descriptor_file.c:1855-2100).
- Disk database: `ddb.adapterType`, geometry, toolsVersion and virtualHWVersion are matched with no effect on reading (libvmdk:libvmdk/libvmdk_descriptor_file.c:2455-2515). Geometry is never checked against the size.

## check: extent table (createType against extent types)
- All extents must have the type of the first (libvmdk:libvmdk/libvmdk_extent_table.c:2021-2100). `FLAT` only with monolithicFlat/2GB flat; `SPARSE` only with monolithicSparse/2GB sparse/streamOptimized; `VMFS` only with vmfs flat types; `VMFSSPARSE` only with vmfsSparse/vmfsThin.
- **`ZERO` is accepted by the parser but refused at data open**, as first extent (not one of the four types) and later (type differs) (libvmdk:libvmdk/libvmdk_extent_table.c:2021-2100). `VMFSRAW`/`VMFSRDM` likewise.
- The number of extent files must equal the number of extents (libvmdk:libvmdk/libvmdk_handle.c:2409).
- FLAT/VMFS: offset inside the file and offset + size within the file length, else refused; extra file length is ignored (libvmdk:libvmdk/libvmdk_extent_table.c:2107-2135). SPARSE/VMFSSPARSE: a nonzero descriptor offset is refused (libvmdk:libvmdk/libvmdk_extent_table.c:2153-2165).

## check: extent file names
- Only the base name after the last path separator is used, joined to the descriptor's directory / data-files path (libvmdk:libvmdk/libvmdk_extent_table.c:960-980). Directory parts in a descriptor are ignored. **Valid?** Only the host's separator counts (`LIBCPATH_SEPARATOR`), so on Linux a `\` path is not cut.
- monolithicSparse or streamOptimized with one SPARSE extent: the opened file is the fallback if the named file does not exist, so a renamed image works; a file with the old name, if present, wins (libvmdk:libvmdk/libvmdk_handle.c:495-560, 1340-1355). **Valid?**

## check: sparse extent header (KDMV)
- A SPARSE or VMFSSPARSE extent file may be `KDMV` or `COWD` in either case (libvmdk:libvmdk/libvmdk_handle.c:2519-2567).
- `version` is read and never tested: 0, 2, 3 and higher are read alike (libvmdk:libvmdk/libvmdk_extent_file.c:769-771). **Valid?/Guard?**
- The four newline bytes must be `\n`, space, `\r\n`, whether or not flag bit 0 is set; refused (libvmdk:libvmdk/libvmdk_extent_file.c:1075-1120).
- Grain size: over 8 sectors and a power of 2, else refused (libvmdk:libvmdk/libvmdk_extent_file.c:956-1020). numGTEsPerGT: 0 refused, any other value accepted (spec: 512) (libvmdk:libvmdk/libvmdk_extent_file.c:1023-1045). **Valid?** If it exceeds the capacity in sectors it is replaced by capacity/grain rounded up (libvmdk:libvmdk/libvmdk_extent_file.c:1057-1065).
- Capacity need not be a multiple of the grain size: notify only (libvmdk:libvmdk/libvmdk_extent_file.c:1061).
- compressAlgorithm other than 0 or 1 refused (libvmdk:libvmdk/libvmdk_extent_file.c:1122-1133). Flags: only bits 1 (secondary GD) and 16 (compression) act; unknown bits ignored (libvmdk:libvmdk/libvmdk_definitions.h.in:136-142). overHead and rgd/gd bounds are not checked. `uncleanShutdown` only stored (libvmdk:libvmdk/libvmdk_handle.c:2625). **Guard?**
- All sparse extents must have the same grain size (libvmdk:libvmdk/libvmdk_handle.c:2609-2620).
- The grains mapped by each extent follow the header's capacity (rounded up to grains), not the descriptor's size (libvmdk:libvmdk/libvmdk_extent_file.c:1714-1789, libvmdk:libvmdk/libvmdk_handle.c:2653). A mismatch is not reported; the effect on reading each extent is `unobserved`. **Guard?**

## check: compression and createType
- A non-streamOptimized image whose KDMV extent has flag 0x10000 is refused (libvmdk:libvmdk/libvmdk_handle.c:2574-2586). COWD extents are exempt.
- streamOptimized without the flag is read as plain grains, whatever compressAlgorithm says (libvmdk:libvmdk/libvmdk_grain_group.c:237-247). **Valid?**

## check: footer (GD_AT_END)
- gdOffset -1 with compressAlgorithm 1: the header is re-read at file length - 1024 (libvmdk:libvmdk/libvmdk_handle.c:2587-2600, libvmdk:libvmdk/libvmdk_extent_file.c:2182-2195). The footer marker and end-of-stream marker are not read; bytes appended after them break it. **Guard?**
- gdOffset -1 without compression is refused (libvmdk:libvmdk/libvmdk_extent_file.c:1140-1158). A footer whose gdOffset is again -1 is not followed; the directory read then fails (`unobserved` which error).

## check: grain directory
- Flag bit 1 set: the redundant directory is used (offset < 0 or 0 refused); else the primary (same tests) (libvmdk:libvmdk/libvmdk_extent_file.c:1399-1500). **Valid?** no fallback from a bad primary to the copy.
- The other directory, if its offset is > 0, is read too and must be fully readable, but its entries are not used or compared (`TODO compare`) (libvmdk:libvmdk/libvmdk_extent_file.c:1450-1555, 2063). Redundant grain tables are never read. So damage in the unused copy is invisible unless the read is short.
- Directory length = entries (capacity / grain table coverage, rounded up) × 4, padded to 512; a short read is refused (libvmdk:libvmdk/libvmdk_extent_file.c:1167-1275, 1654-1665).
- Entry 0: whole table sparse. Any other value is used as a sector with no bounds or overlap check; 1 is not special (libvmdk:libvmdk/libvmdk_extent_file.c:1704-1712). **Guard?**

## check: grain table and GTE values 0 and 1
- GTE 0: sparse. Any other value, **1 included**, is a sector number: the zeroed-grain flag (bit 2) is ignored, so a GTE 1 grain returns the bytes at sector 1 instead of zeros (libvmdk:libvmdk/libvmdk_grain_group.c:237-251).
- A table or grain beyond the file end gives an error on that access, not at open (libvmdk:libvmdk/libvmdk_extent_file.c:2372-2390, libvmdk:libvmdk/libvmdk_grain_data.c:485-500). Offsets into metadata are followed. **Guard?**

## check: compressed grains and markers
- The grain's 12-byte header is read at the GTE sector: LBA (ignored apart from being multiplied by the grain size) and size (libvmdk:libvmdk/libvmdk_grain_data.c:241-267). A wrong LBA is not detected. **Guard?**
- Size 0 or above the allocation maximum refused (libvmdk:libvmdk/libvmdk_grain_data.c:392-400). Data is zlib-wrapped (RFC 1950): zlib `uncompress` or the library's own zlib reader, by build (libvmdk:libvmdk/libvmdk_compression.c:128-216); bare deflate refused (spec names RFC 1951).
- A grain inflating to more than one grain fails (libvmdk:libvmdk/libvmdk_compression.c:154-168). One inflating to less is returned short and the following data shifts down: the read advances by the short length but moves to the next grain (libvmdk:libvmdk/libvmdk_handle.c:3204-3247). **Guard?** (short final or non-final grain; outcome `unobserved`).
- With compression, tables load the size of every non-sparse entry from its header at table load, so one bad grain offset fails the whole table (libvmdk:libvmdk/libvmdk_grain_group.c:253-295).
- Grain table, grain directory, footer and end-of-stream markers are never scanned; no stream walk or recovery of a truncated stream.

## check: COWD extent header
- Read: version, flags, capacity, grain size (32-bit), GD sector, GD entry count; table size fixed at 4096 entries (libvmdk:libvmdk/libvmdk_extent_file.c:741-765, 1161-1163).
- No version, flag, power-of-2 or minimum grain size test (only nonzero); no redundant directory; GD entry count is taken from the header (libvmdk:libvmdk/libvmdk_extent_file.c:956-1000, 1161-1180). **Guard?** e.g. grain size 1 is accepted.
- Parent name, generation, CHS and dirty fields are not used: a COWD child is tied to a parent only by its text descriptor.

## check: parent and CID
- Reading any data of an image with parentCID set and not ffffffff requires a parent handle, even for allocated grains (libvmdk:libvmdk/libvmdk_handle.c:2981-2993).
- Setting the parent requires its CID to equal the child's parentCID, else error (libvmdk:libvmdk/libvmdk_handle.c:3845-3860). A parent without CID is `unobserved`.
- Sparse grain: read from the parent at the same offset, else zeros (libvmdk:libvmdk/libvmdk_handle.c:3111-3160). A parent smaller than the child gives a short read and an error (libvmdk:libvmdk/libvmdk_handle.c:3150-3165). GTE 1 in a child reads sector 1, not zeros.
- With FLAT extents the extent stream is read and no parent is consulted (libvmdk:libvmdk/libvmdk_handle.c:3028-3071).

## check: vmdkinfo output
- Opens only the opened file (descriptor or sparse header + embedded descriptor), not the extent data (libvmdk:vmdktools/info_handle.c:215, libvmdk:vmdktools/vmdkinfo.c:255). So grain, table and most extent-header damage, ZERO extents and unsupported createTypes are not noticed.
- Prints: disk type (a name per type, else "Unknown"), media size, content identifier, parent content identifier and parent filename when present, number of extents, and per extent filename, type, start offset and size (libvmdk:vmdktools/info_handle.c:375-930). It prints no version, encoding, geometry, adapter, access mode or dirty flag. Extent type names: Flat, Sparse, VMFS flat, VMFS sparse, VMFS RAW, VMFS RDM, Zero, else Unknown.

## check: vmdkmount parent chain
- If parentCID is set and not ffffffff, the parent is opened from `<image dir>` joined with the whole parentFileNameHint, recursively (libvmdk:vmdktools/mount_handle.c:522-545, 629-760, 874-893).
- A parent whose type is not 2GB flat/sparse, monolithicSparse, streamOptimized or a vmfs type is skipped, **monolithicFlat included**; no parent is set and reads then fail (libvmdk:vmdktools/mount_handle.c:844-929). **Valid?** (flat base under a sparse child is valid).

## area: documented forms the spec does not state
From the format document (`libvmdk:documentation/VMWare Virtual Disk Format (VMDK).asciidoc`), all `documented`:
- descriptor `version` 2 and 3; header version 3 (extents over 2 GiB, change block tracking) (asciidoc:171, 461-470); header version 2 "encrypted disk" support, said never implemented (asciidoc:464-466).
- `encoding` key with Windows codepages (asciidoc:189-200); `isNativeSnapshot` (asciidoc:180); CID `fffffffe` meaning use `ddb.longContentID` (marked uncertain; asciidoc:152-200, 380).
- createTypes beyond the spec, `vmfsSparse`/`vmfsThin` on COWD extents (asciidoc:244-250); the `# Change Tracking File` section and the CBT file with signature `a2 72 19 f6` (asciidoc:336-350, 888-905).
- `ddb.uuid`, `ddb.longContentID`, `ddb.toolsVersion`, `ddb.thinProvisioned`, adapter `legacyESX` (asciidoc:380-433).
- COWD (ESX Server Sparse) header of 2048 bytes: root form with CHS, child form with parent filename and generation, dirty flag, fixed 4096-entry tables (asciidoc:795-886). Hosted (Workstation) COWD: no separate form described.
- GD_AT_END with footer; markers (asciidoc:517-521, 555-700); grain data "ZLIB compressed" though the compression table says RFC 1951 (asciidoc:552, 784).
- Corruption seen: qemu-img tables with more entries than the capacity needs (asciidoc:908-912).
- seSparse: not mentioned; the code has no such support.
