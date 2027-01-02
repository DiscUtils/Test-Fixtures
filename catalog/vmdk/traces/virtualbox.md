# VirtualBox 7.2.24 trace (VMDK backend, source only, not run)

Tool sections (`VBoxManage:*`, `base:`) then reader sections (`reader:*`, `check:`). Offsets are sectors of 512 bytes unless said. `x.vmdk` stands for the image name. Base values are worked from the code, not observed.

## VBoxManage:variant-parsing
- Names are matched case-insensitively by prefix of the given length: standard (resets), fixed/static, Diff, split2g, stream/streamoptimized, esx, formatted, raw/rawdisk; other flags accumulate; anything else is a parse error (virtualbox:src/VBox/Frontends/VBoxManage/VBoxManageDisk.cpp:77-125).
- `--size` is required except with RawDisk (virtualbox:src/VBox/Frontends/VBoxManage/VBoxManageDisk.cpp:470); `--diffparent` sets the variant to Diff (virtualbox:src/VBox/Frontends/VBoxManage/VBoxManageDisk.cpp:495).
- vmdkCreate refuses: type not HDD, unknown flags; size 0, or sparse >= 256 TiB - 64 KiB (not RawDisk); Stream with anything but Diff; ESX without Fixed (assert) (virtualbox:src/VBox/Storage/VMDK.cpp:7210-7232).
- Descriptor buffer: 20 sectors, 200 sectors with Split2G (virtualbox:src/VBox/Storage/VMDK.cpp:7249-7253).

## VBoxManage:descriptor-text
- Lines in this order: `# Disk DescriptorFile`, `version=1`, CID, parentCID, createType, blank, `# Extent description`, extent lines, blank, `# The disk Data Base ` (trailing space), `#DDB`, blank, `ddb.virtualHWVersion = "4"`, then further ddb keys (virtualbox:src/VBox/Storage/VMDK.cpp:2229-2272, virtualbox:src/VBox/Storage/VMDK.cpp:5879-5890).
- LF line ends, one per line (virtualbox:src/VBox/Storage/VMDK.cpp:2619-2659). New keys are written `key=value`; CID is `%08x` of a random u32 unquoted, parentCID `ffffffff`; createType and ddb values are quoted (virtualbox:src/VBox/Storage/VMDK.cpp:1709-1712, virtualbox:src/VBox/Storage/VMDK.cpp:2263-2272, virtualbox:src/VBox/Storage/VMDK.cpp:1763).
- ddb keys added: adapterType `ide` (`lsilogic` for ESX); PCHS `ddb.geometry.cylinders/heads/sectors` only if the caller passed all three non-zero (always for RawDisk: min(size/512/16/63,16383)/16/63); LCHS `ddb.geometry.biosCylinders/biosHeads/biosSectors` likewise; then ddb.uuid.image, .parent, .modification, .parentmodification (the last three nil unless a diff) (virtualbox:src/VBox/Storage/VMDK.cpp:2272, virtualbox:src/VBox/Storage/VMDK.cpp:5659, virtualbox:src/VBox/Storage/VMDK.cpp:5892-5923, virtualbox:src/VBox/Storage/VMDK.cpp:5788-5800). What geometry VBoxManage passes: unobserved.
- Extent line: `RW <sectors> SPARSE "<name>"`, `... FLAT "<name>" <offset>`, `... VMFS "<name>"`, `... ZERO ` (trailing space) (virtualbox:src/VBox/Storage/VMDK.cpp:1838-1865).
- Separate descriptor file: written at 0 and truncated to the text length (virtualbox:src/VBox/Storage/VMDK.cpp:2684-2719). Embedded: the whole descriptorSize area is written, zero padded (virtualbox:src/VBox/Storage/VMDK.cpp:2693-2707, virtualbox:src/VBox/Storage/VMDK.cpp:2612-2613).

## VBoxManage:sparse-header
- 512-byte KDMV header: magic 0, version 4, flags 8, capacity 12, grainSize 20, descriptorOffset 28, descriptorSize 36, numGTEsPerGT 44, rgdOffset 48, gdOffset 56, overHead 64, uncleanShutdown 72, `\n`,space,`\r\n` 73-76, compressAlgorithm 77 (virtualbox:src/VBox/Storage/VMDK.cpp:2983-3024).
- flags: bit0 always, bit1 when there is an RGD, bits 16+17 for stream (virtualbox:src/VBox/Storage/VMDK.cpp:2986-2990). grain 128 sectors, 512 GTEs, capacity = size rounded up to 64 KiB, version 1 / compression 0 (stream: 3 / 1) (virtualbox:src/VBox/Storage/VMDK.cpp:5604-5619). Descriptor extent sector count is the unrounded size (virtualbox:src/VBox/Storage/VMDK.cpp:5631).
- uncleanShutdown is 1 while open for writing, rewritten 0 at close (virtualbox:src/VBox/Storage/VMDK.cpp:5630, virtualbox:src/VBox/Storage/VMDK.cpp:6115-6125).

## VBoxManage:gd-gt-placement
- Start sector = max(descriptorOffset+descriptorSize, 1) (virtualbox:src/VBox/Storage/VMDK.cpp:5638-5642). RGD at start, its GTs directly after it, then GD, then its GTs; each GD rounded to a sector, GTs (numGD*2048 bytes) contiguous; overHead = end rounded up to the grain; the file is set to that length; all GTs preallocated, GD[i] = first GT sector + 4i (virtualbox:src/VBox/Storage/VMDK.cpp:1415-1458, virtualbox:src/VBox/Storage/VMDK.cpp:1470-1507).
- Data grains are appended after overHead in allocation order; GT and RGT entries are both updated (virtualbox:src/VBox/Storage/VMDK.cpp:6543-6630).

## base: VBoxManage Standard, 1 MiB
- One file, embedded descriptor, createType monolithicSparse (virtualbox:src/VBox/Storage/VMDK.cpp:5593-5600, virtualbox:src/VBox/Storage/VMDK.cpp:5679-5680). Header: version 1, flags 3, capacity 2048, descriptorOffset 1, descriptorSize 20, rgdOffset 21, gdOffset 26, overHead 128.
- Sectors: header 0; descriptor 1-20; RGD 21; RGT 22-25; GD 26; GT 27-30; data from 128. RGD[0]=22, GD[0]=27. Length 65536 bytes when nothing is written (worked from (virtualbox:src/VBox/Storage/VMDK.cpp:1405-1458)).
- Extent line `RW 2048 SPARSE "<file name>"`.

## base: VBoxManage Fixed, 1 MiB
- Descriptor file `x.vmdk` + `x-flat.vmdk` (1048576 bytes preallocated); createType monolithicFlat; line `RW 2048 FLAT "x-flat.vmdk" 0` (virtualbox:src/VBox/Storage/VMDK.cpp:5502-5504, virtualbox:src/VBox/Storage/VMDK.cpp:5538-5542, virtualbox:src/VBox/Storage/VMDK.cpp:5582-5590, virtualbox:src/VBox/Storage/VMDK.cpp:5665-5671). No header, GD or GT.

## base: VBoxManage Split2G, 2048 MiB
- Split size 2047 MiB; extents = ceil(size/split); `x-s001.vmdk`, `x-s002.vmdk`; createType twoGbMaxExtentSparse (virtualbox:src/VBox/Storage/VMDK.cpp:217, virtualbox:src/VBox/Storage/VMDK.cpp:5484-5491, virtualbox:src/VBox/Storage/VMDK.cpp:5548, virtualbox:src/VBox/Storage/VMDK.cpp:5679-5680). Extent headers have descriptorOffset 0 and size 0 (virtualbox:src/VBox/Storage/VMDK.cpp:5593-5600).
- Lines `RW 4192256 SPARSE "x-s001.vmdk"`, `RW 2048 SPARSE "x-s002.vmdk"`.
- s001: capacity 4192256, 64 GDEs; RGD 1, RGT 2-257, GD 258, GT 259-514, overHead 640, length 327680. s002: RGD 1, RGT 2-5, GD 6, GT 7-10, overHead 128, length 65536.

## base: VBoxManage Split2G, 1 MiB (one extent)
- With size <= 2047 MiB there is one extent: createType monolithicSparse, embedded descriptor, no -s001 file, but descriptorSize 200 (virtualbox:src/VBox/Storage/VMDK.cpp:5502, virtualbox:src/VBox/Storage/VMDK.cpp:5523-5529, virtualbox:src/VBox/Storage/VMDK.cpp:5593-5597, virtualbox:src/VBox/Storage/VMDK.cpp:5679-5680, virtualbox:src/VBox/Storage/VMDK.cpp:7249-7250). rgdOffset 201, RGT 202-205, gdOffset 206, GT 207-210, overHead 256, length 131072.

## base: VBoxManage Fixed,Split2G, 2048 MiB
- `x-f001.vmdk` (4192256 sectors) and `x-f002.vmdk` (2048), createType twoGbMaxExtentFlat, FLAT lines with offset 0 (virtualbox:src/VBox/Storage/VMDK.cpp:5538-5545, virtualbox:src/VBox/Storage/VMDK.cpp:5563-5564, virtualbox:src/VBox/Storage/VMDK.cpp:5669-5671). At <= 2047 MiB: `x-flat.vmdk` and monolithicFlat (virtualbox:src/VBox/Storage/VMDK.cpp:5540-5542, virtualbox:src/VBox/Storage/VMDK.cpp:5670).

## base: VBoxManage ESX (Fixed,ESX), 1 MiB
- As Fixed, but `RW 2048 VMFS "x-flat.vmdk"` without offset, createType vmfs, ddb.adapterType lsilogic (virtualbox:src/VBox/Storage/VMDK.cpp:5623-5624, virtualbox:src/VBox/Storage/VMDK.cpp:5655-5662, virtualbox:src/VBox/Storage/VMDK.cpp:5667-5668, virtualbox:src/VBox/Storage/VMDK.cpp:1857-1865).

## base: VBoxManage Stream, 1 MiB
- One file, opened write-only (virtualbox:src/VBox/Storage/VMDK.cpp:5728-5732). Header 0: version 3, flags 0x30001, capacity 2048, descriptorOffset 1, rgdOffset 0, gdOffset 0xffffffffffffffff, overHead 128, uncleanShutdown 0, compression 1 (virtualbox:src/VBox/Storage/VMDK.cpp:5743-5763, virtualbox:src/VBox/Storage/VMDK.cpp:2986-3006).
- Descriptor at sector 1; descriptorSize = text length rounded up to sectors (1 or 2; exact value unobserved) (virtualbox:src/VBox/Storage/VMDK.cpp:5939-5949). createType streamOptimized, extent access written from READONLY, i.e. `RDONLY 2048 SPARSE "x.vmdk"` (virtualbox:src/VBox/Storage/VMDK.cpp:5759, virtualbox:src/VBox/Storage/VMDK.cpp:1838-1862).
- Nothing written: GD marker sector 128, GD 129, footer marker 130, footer header 131, EOS 132; length 68096; GD[0]=0 (virtualbox:src/VBox/Storage/VMDK.cpp:6057-6060, virtualbox:src/VBox/Storage/VMDK.cpp:6158-6210).
- One grain at LBA 0 taking k sectors: grain marker 128; GT marker 128+k; GT 4 sectors; GD marker 133+k; GD 134+k; footer marker 135+k; footer 136+k; EOS 137+k; length (138+k)*512.

## VBoxManage:Stream markers and footer
- Grain: {u64 LBA, u32 compressed size} then zlib-wrapped deflate (default level) from byte 12, padded to 512; RTZip's leading type byte is dropped (virtualbox:src/VBox/Storage/VMDK.cpp:907-930, virtualbox:src/VBox/Storage/VMDK.cpp:958-983).
- Metadata marker: 512 bytes, u64 number of sectors, u32 size 0 at 8, u32 type at 12: GT=1 (value 4), GD=2 (GD sectors), FOOTER=3 (value 1), EOS all zero (virtualbox:src/VBox/Storage/VMDK.cpp:150-167, virtualbox:src/VBox/Storage/VMDK.cpp:6055-6060, virtualbox:src/VBox/Storage/VMDK.cpp:6160-6167, virtualbox:src/VBox/Storage/VMDK.cpp:6185-6190, virtualbox:src/VBox/Storage/VMDK.cpp:6203-6208).
- A GT is written when writing moves to the next GDE and at close; an all-zero GT is not written and its GDE stays 0 (virtualbox:src/VBox/Storage/VMDK.cpp:6030-6048, virtualbox:src/VBox/Storage/VMDK.cpp:6535-6545).
- Footer header = the header with the real gdOffset, rgdOffset 0 (virtualbox:src/VBox/Storage/VMDK.cpp:2996-3017, virtualbox:src/VBox/Storage/VMDK.cpp:6175-6198).
- Writes: must start on a grain, be whole except the last, ascend (else error); all-zero grains skipped unless HONOR_ZEROES; a short last grain is zero padded to a full grain (virtualbox:src/VBox/Storage/VMDK.cpp:6434-6530). A partial rewrite is refused (virtualbox:src/VBox/Storage/VMDK.cpp:7760-7870).

## VBoxManage:Diff
- Backend accepts Diff with sparse kinds; VD.cpp sets the child's ddb.uuid.parent to the parent's ddb.uuid.image and parentmodification to its modification UUID (virtualbox:src/VBox/Storage/VD.cpp:6476-6497).
- The VMDK backend writes parentCID `ffffffff` in every image and never writes parentFileNameHint (virtualbox:src/VBox/Storage/VMDK.cpp:2269-2270) (no other write of either key in the file).
- A Diff of a FIXED base: VD.cpp refuses Fixed on a non-empty chain (virtualbox:src/VBox/Storage/VD.cpp:5634-5647) (at open; creation path unobserved).

## VBoxManage:RawDisk full device
- Properties RawDrive (required), Partitions, BootSector, Relative; Relative and BootSector refused without Partitions (virtualbox:src/VBox/Storage/VMDK.cpp:4960-5110).
- Descriptor file only: one line `RW|RDONLY <sectors> FLAT "<device path>" 0`, createType fullDevice (virtualbox:src/VBox/Storage/VMDK.cpp:5255-5300, virtualbox:src/VBox/Storage/VMDK.cpp:5463-5465, virtualbox:src/VBox/Storage/VMDK.cpp:1857-1862).

## VBoxManage:RawDisk partitionedDevice
- createType partitionedDevice (virtualbox:src/VBox/Storage/VMDK.cpp:5464). Gaps and unselected partitions become `RW <n> ZERO ` extents, as does the tail up to the size (virtualbox:src/VBox/Storage/VMDK.cpp:5358-5364, virtualbox:src/VBox/Storage/VMDK.cpp:5440-5460).
- Partition tables are copied into `x-pt.vmdk`, referenced as FLAT with the sector offset inside that file (virtualbox:src/VBox/Storage/VMDK.cpp:5340-5345, virtualbox:src/VBox/Storage/VMDK.cpp:5370-5408); selected partitions are FLAT on the device (or partition device with Relative) with offset = start sector, RW or RDONLY (virtualbox:src/VBox/Storage/VMDK.cpp:5412-5438).
- Layout depends on the host disk: not a fixed base; device mappings need a real block device (unobserved).

## reader:open and descriptor location
- First 4 bytes `KDMV` -> embedded path, anything else -> text descriptor (virtualbox:src/VBox/Storage/VMDK.cpp:3581-3589). Embedded: descriptorOffset and descriptorSize both non-zero, else refused (virtualbox:src/VBox/Storage/VMDK.cpp:3328-3332, virtualbox:src/VBox/Storage/VMDK.cpp:3411-3412); offset non-zero with size 0 refused (virtualbox:src/VBox/Storage/VMDK.cpp:2855-2857); so a split extent opened alone is refused.
- Text: file >= 50 bytes, else refused; at most 128 KiB is read, larger is cut off silently (virtualbox:src/VBox/Storage/VMDK.cpp:3437-3451).
- descriptorSize < 3 with GD (and RGD) >= 4 sectors further is raised to 4 in memory, and written to the header on a read-write open (virtualbox:src/VBox/Storage/VMDK.cpp:3347-3372).
- Embedded descriptor: exactly one extent line (virtualbox:src/VBox/Storage/VMDK.cpp:2321-2325); the line's type and name are parsed, but the opened file is used as the extent (virtualbox:src/VBox/Storage/VMDK.cpp:3320-3323).

## check: signature line
- Line 1 must equal exactly one of `# Disk DescriptorFile`, `# Disk Descriptor File`, `#Disk Descriptor File`, `#Disk DescriptorFile` (case, no trailing space, no BOM), else refused (virtualbox:src/VBox/Storage/VMDK.cpp:2099-2104).

## check: line ends
- LF or CRLF; a CR not followed by LF refused; the text ends at the first NUL; 1100 lines or more refused (virtualbox:src/VBox/Storage/VMDK.cpp:393, virtualbox:src/VBox/Storage/VMDK.cpp:2042-2080).

## check: entry order and comments
- Lines starting `#` and empty lines ignored. A line starting `RW`, `RDONLY`, `NOACCESS` is an extent, `ddb.` a database entry, anything else (also a line with leading blank) a base entry (virtualbox:src/VBox/Storage/VMDK.cpp:2115-2166).
- Order is enforced: base entries, extents, ddb; an extent needs an earlier base entry, ddb needs an earlier extent, a base entry after either is refused (virtualbox:src/VBox/Storage/VMDK.cpp:2122-2160). Unknown base and ddb keys are ignored.

## check: key lookup, quotes and spaces
- Case-sensitive prefix match at column 0, then optional blanks/tabs, then `=`; first occurrence wins; duplicates not reported (virtualbox:src/VBox/Storage/VMDK.cpp:1590-1600).
- Value: leading blanks skipped; quoted (up to the next `"`, rest ignored; no closing quote refused) or a bare word up to blank/tab (virtualbox:src/VBox/Storage/VMDK.cpp:1536-1553). Applies to createType and ddb values (virtualbox:src/VBox/Storage/VMDK.cpp:1747, virtualbox:src/VBox/Storage/VMDK.cpp:1929-1975).
- `version` is read without unquoting, as a decimal: a quoted `version="1"` fails (virtualbox:src/VBox/Storage/VMDK.cpp:1725-1745).

## check: descriptor version
- `version` required and must be 1 (virtualbox:src/VBox/Storage/VMDK.cpp:2291-2295).

## reader:createType
- Required; compared case-sensitively: twoGbMaxExtentSparse/Flat -> split; partitionedDevice/fullDevice -> raw; streamOptimized -> compressed reading; vmfs -> fixed+ESX; any other value accepted without effect (virtualbox:src/VBox/Storage/VMDK.cpp:2298-2312). CID and parentCID are never read by this backend (no read of either key in the file; open accepts any value).

## reader:extent line syntax
- `RW|RDONLY|NOACCESS`, one space, decimal sectors, one space, `SPARSE|FLAT|ZERO|VMFS`; more spaces or tabs refused (virtualbox:src/VBox/Storage/VMDK.cpp:2340-2391). VMFSSPARSE, SESPARSE, VMFSRDM, VMFSRAW are refused (virtualbox:src/VBox/Storage/VMDK.cpp:2370-2391, virtualbox:src/VBox/Storage/VMDK.cpp:2405-2406).
- ZERO: at most one trailing space, no name, no offset (virtualbox:src/VBox/Storage/VMDK.cpp:2393-2400). Others: one space, name quoted or bare, optional one space and decimal offset (a bare trailing space is accepted); any other trailing text refused (virtualbox:src/VBox/Storage/VMDK.cpp:2405-2428).
- A bare name at the very end of a line makes the parser look one byte past the terminator, so it can be refused depending on the next line (virtualbox:src/VBox/Storage/VMDK.cpp:1542-1562, virtualbox:src/VBox/Storage/VMDK.cpp:2414-2428).
- Name is relative to the descriptor's directory unless it starts with the host's path separator (virtualbox:src/VBox/Storage/VMDK.cpp:3477-3501). A missing extent file fails the open (virtualbox:src/VBox/Storage/VMDK.cpp:3512-3546).

## reader:extent types and offsets
- Disk size = sum of the line sector counts; no comparison with sparse capacity or file length (virtualbox:src/VBox/Storage/VMDK.cpp:3646-3661). Extents are concatenated in line order (virtualbox:src/VBox/Storage/VMDK.cpp:6332-6340).
- The offset field is added to the sector within the extent, for FLAT, VMFS and also SPARSE (virtualbox:src/VBox/Storage/VMDK.cpp:6336, virtualbox:src/VBox/Storage/VMDK.cpp:7717-7721, virtualbox:src/VBox/Storage/VMDK.cpp:7665).
- FLAT/VMFS: direct read; file size not checked at open (strict check compiled out unless VBOX_WITH_VMDK_STRICT_SIZE_CHECK), so a short file errs on access (virtualbox:src/VBox/Storage/VMDK.cpp:2915-2928, virtualbox:src/VBox/Storage/VMDK.cpp:7717-7721). ZERO reads zeros (virtualbox:src/VBox/Storage/VMDK.cpp:7722-7724).
- NOACCESS: the file is opened, a read returns an error (virtualbox:src/VBox/Storage/VMDK.cpp:7640-7730). RDONLY opens the file read-only (virtualbox:src/VBox/Storage/VMDK.cpp:3508).

## check: sparse header
- Magic; version 1 or 3 only (2 refused); with flags bit0 the four line-end bytes must match; descriptorSize <= 20480 (virtualbox:src/VBox/Storage/VMDK.cpp:2736-2760, virtualbox:src/VBox/Storage/VMDK.cpp:213). Other flag bits, including bit 2 (zeroed grain GTE), are not checked or used except bit1 and bit17 (virtualbox:src/VBox/Storage/VMDK.cpp:2794, virtualbox:src/VBox/Storage/VMDK.cpp:2844-2853).
- rgdOffset used only with bit1 (virtualbox:src/VBox/Storage/VMDK.cpp:2844-2853). grainSize a power of two >= 8; numGTEsPerGT a power of two >= 128 (virtualbox:src/VBox/Storage/VMDK.cpp:2934-2945); numGTEsPerGT*grainSize non-zero and <= 2^32-1 (virtualbox:src/VBox/Storage/VMDK.cpp:2869-2872). capacity, overHead, gdOffset, rgdOffset are not range checked (unchecked allocation from capacity and unchecked pointers) (virtualbox:src/VBox/Storage/VMDK.cpp:2836-2877).
- uncleanShutdown stored, nothing decided from it; a read-write open sets it and close clears it (virtualbox:src/VBox/Storage/VMDK.cpp:2842, virtualbox:src/VBox/Storage/VMDK.cpp:3394-3399, virtualbox:src/VBox/Storage/VMDK.cpp:3530-3534, virtualbox:src/VBox/Storage/VMDK.cpp:6115-6125). compressAlgorithm is stored and never tested: compression is chosen by createType only (virtualbox:src/VBox/Storage/VMDK.cpp:2843, virtualbox:src/VBox/Storage/VMDK.cpp:2309-2310).

## check: grain directory vs redundant copy
- At open, if bit1 and rgdOffset != 0 and no SKIP_CONSISTENCY_CHECKS: per GDE both zero skip; one zero, or equal sector numbers, refused; each GT and RGT pair is read and must be byte-identical, else refused; no repair, no fallback to the redundant copy (virtualbox:src/VBox/Storage/VMDK.cpp:1221-1373).
- Without bit1 or with rgdOffset 0 only GD is read. A GD that cannot be read refuses the open (virtualbox:src/VBox/Storage/VMDK.cpp:1214-1220, virtualbox:src/VBox/Storage/VMDK.cpp:1386-1388).

## reader:GD and GTE values
- GD index >= ceil(capacity/(GTEs*grain)) is an error; GDE 0 -> unallocated (virtualbox:src/VBox/Storage/VMDK.cpp:6366-6400, virtualbox:src/VBox/Storage/VMDK.cpp:2876). GTE 0 -> unallocated (zeros, or the parent); any other value is used as a sector number, so GTE 1 reads file data at byte 512 and not zeros (virtualbox:src/VBox/Storage/VMDK.cpp:6400-6433). No check against overHead, file length or overlap. The RGD is never used for reads (virtualbox:src/VBox/Storage/VMDK.cpp:6390-6433).
- Unallocated in a non-sequential open returns BLOCK_FREE (virtualbox:src/VBox/Storage/VMDK.cpp:7668-7676).

## reader:stream random access
- Footer is used when flags bit17 and header gdOffset = all ones: header re-read from file end - 1024 and validated like a header (no marker or EOS check); GD, descriptor location and other fields come from it; writes prohibited (virtualbox:src/VBox/Storage/VMDK.cpp:2794-2830). A footer whose gdOffset is still all ones is refused (virtualbox:src/VBox/Storage/VMDK.cpp:2859-2865). Without bit17 an all-ones gdOffset is refused too (virtualbox:src/VBox/Storage/VMDK.cpp:2859-2865).
- createType streamOptimized: each grain is read via its marker: size 0, size >= 2*grain or larger than the buffer refused; inflated length must equal exactly one grain; zlib wrapper required; marker LBA not compared (virtualbox:src/VBox/Storage/VMDK.cpp:820-903, virtualbox:src/VBox/Storage/VMDK.cpp:7690-7712). Opening with ASYNC_IO is not supported (virtualbox:src/VBox/Storage/VMDK.cpp:3386-3403).

## reader:stream sequential access
- READONLY+SEQUENTIAL open: no GD read; starts at overHead and walks markers: GT, GD, FOOTER (skips 2), UNSPECIFIED skipped, EOS ends, other types error; grains behind the wanted one skipped, grain LBAs must ascend (virtualbox:src/VBox/Storage/VMDK.cpp:2955-2963, virtualbox:src/VBox/Storage/VMDK.cpp:6887-7060). Footer not read, header gdOffset all ones allowed (virtualbox:src/VBox/Storage/VMDK.cpp:2812-2815, virtualbox:src/VBox/Storage/VMDK.cpp:2859-2865).

## reader:descriptor UUIDs and geometry
- ddb.uuid.image/modification/parent/parentmodification optional; missing: nil when read-only, on read-write open image and modification get random UUIDs, parent ones nil, and are written into the descriptor; a malformed UUID fails the open (virtualbox:src/VBox/Storage/VMDK.cpp:2498-2594, virtualbox:src/VBox/Storage/VMDK.cpp:1962-1976).
- PCHS: heads > 16, sectors > 63 or any zero -> 16/63 and cylinders computed (written back on read-write non-stream open); LCHS with any zero -> all zero; non-numeric value fails the open (virtualbox:src/VBox/Storage/VMDK.cpp:2433-2496, virtualbox:src/VBox/Storage/VMDK.cpp:3627-3639).

## reader:parent by UUID
- The backend reports ddb.uuid.parent; VD.cpp only marks an image as diff when it is non-null (virtualbox:src/VBox/Storage/VD.cpp:5650-5660). parentFileNameHint, parentCID and CID play no part in the backend; the caller supplies the chain in order. Matching the child's parent UUID with the registered parent is done above these files: unobserved (no such check found in VD.cpp).
- An unallocated grain of a diff image reads from the previous image of the chain.

## check: checker and repair
- VMDK.cpp has no check or repair operation; the only consistency check is the GD/RGD comparison at open (virtualbox:src/VBox/Storage/VMDK.cpp:1221-1373).
