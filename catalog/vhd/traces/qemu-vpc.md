# Trace: QEMU vpc driver and qemu-img (qemu v11.2.0, VHD)

Pointers are into the cache at commit 88504569ca0b (`catalog/vhd/sources.json`). QEMU is not the reference; this is what one writer writes and one reader does.
Not in the cache: `block.c`, `block/io.c`, `block/file-posix.c`, `util/`. Behaviour decided there is `unobserved`.

## qemu-img:subformat
- Option `subformat` = `dynamic` (default) or `fixed`; no differencing value (`qemu:block/vpc.c:1210-1214 vpc_create_opts`, `qemu:qapi/block-core.json:5444 BlockdevVpcSubformat`, `qemu:docs/system/qemu-block-drivers.rst.inc:338`).
- Default set in `qemu:block/vpc.c:1000-1012 vpc_co_create`: dynamic -> footer type 3, fixed -> type 2.
- Path: `qemu:block/vpc.c:1098 vpc_co_create_opts` renames `force_size` to `force-size` (1107-1119), creates and opens the protocol file (1121-1131), calls `vpc_co_create` (1168). `vpc_create_opts` keys are removed from the option set before the protocol file is created (`qemu:block/vpc.c:1113`, `del=true`), so the file starts empty (the helper is not in the cache: `unobserved`; `qemu:tests/qemu-iotests/266.out:2` shows size 0 only for blockdev-create).

## qemu-img:size
- Rounded up to a multiple of 512 (`qemu:block/vpc.c:1150-1153`, silent).
- Without `force_size` it is then rounded up to a whole CHS product (`qemu:block/vpc.c:1155-1164`): `calculate_rounded_image_size` asks `calculate_geometry` for total_sectors+i until C*H*S >= total_sectors (`qemu:block/vpc.c:950-954`). The image is silently larger than asked: 64M -> 67125248 bytes, 128M -> 134250496 (`qemu:tests/qemu-iotests/266.out:12-20,34-42`).
- Geometry (`qemu:block/vpc.c:792-828 calculate_geometry`): total clamped to 65535*16*255. If >= 65535*16*63: S=255, H=16. Else S=17, H=max(ceil((total/17)/1024),4); if total/17 >= H*1024 or H>16: S=31, H=16; if still >= H*1024: S=63, H=16. C=(total/S)/H, rounded down.
- If the CHS product equals 65535*16*255, sectors = size/512 exactly; more than 0xff000000 sectors -> "Disk size is too large, max size is 2040 GiB", -EFBIG (`qemu:block/vpc.c:956-962`).
- `blockdev-create` (not qemu-img) does not round: a size that is not CHS-exact and not forced is refused, "The requested image size cannot be represented in CHS geometry" (`qemu:block/vpc.c:1035-1044`, `qemu:tests/qemu-iotests/266.out:77-79`).
- Size 0: the loop does not run, C=H=S=0, 0 sectors (`qemu:block/vpc.c:951`). Whether such an image then opens is `unobserved`.

## qemu-img:force_size
- Boolean, default off (`qemu:block/vpc.c:1216-1222`, `qemu:qapi/block-core.json:5457-5459`). The iotest writes `-o force_size` with no value (`qemu:tests/qemu-iotests/146:166`).
- On: C=65535, H=16, S=255 written regardless of size (`qemu:block/vpc.c:944-948`); current_size = orig_size = requested size rounded to 512 only; creator app `qem2` instead of `qemu` (`qemu:block/vpc.c:1050-1054`); 2040 GiB limit applies (959).
- Off: creator app `qemu`, size CHS-rounded. The code's hint says a forced image is incompatible with Virtual PC (`qemu:block/vpc.c:1039-1041`).

## qemu-img create -f vpc
Footer (512 bytes, big-endian; `qemu:block/vpc.c:64-98`, filled at 1046-1080; everything else zero):

| Offset | Field | Value |
|---|---|---|
| 0 | cookie | `conectix` |
| 8 | features | 2 |
| 12 | version | 0x00010000 |
| 16 | data_offset | 512 (dynamic); 0xFFFFFFFFFFFFFFFF (fixed) |
| 24 | timestamp | now - 946684800 |
| 28 | creator app | `qemu` or `qem2` |
| 32 | creator version | major 5, minor 3 |
| 36 | creator OS | `Wi2k` |
| 40 / 48 | original / current size | the same value |
| 56 | geometry | C(2), H(1), S(1) |
| 60 | type | 3 or 2 |
| 64 | checksum | one's complement of the byte sum of all 512 bytes, field zero (`qemu:block/vpc.c:180-190,1080`) |
| 68 | unique id | `qemu_uuid_generate`, raw 16 bytes (1077-1078; byte layout `unobserved`) |
| 84 | saved state | 0 |

Dynamic layout (`qemu:block/vpc.c:830-896 create_dynamic_disk`): block_size fixed at 0x200000, no option (841); entries = ceil(sectors/4096) (842); BAT bytes = entries*4 rounded up to 512.
Write order: footer copy at 0 (844); end footer at 1536+BAT bytes (849-850); BAT at 1536, all 0xFF including the padding of the last sector (856-865); dynamic header at 512 (886-888). File length = 1536 + BAT bytes + 512. No sync between these writes.
Dynamic header (1024 bytes): `cxsparse`; data_offset all 64 bits set (876, comment says MS tools expect this); table_offset 1536 (877); version 0x00010000; block_size; max_table_entries; checksum as for the footer (882-883, field at offset 36); parent uuid, time, name and locators all zero (868).
Fixed layout (`qemu:block/vpc.c:898-919 create_fixed_disk`): truncate to current_size+512 with PREALLOC_MODE_OFF (904-906), footer written at current_size (911). No footer at offset 0, no header, no BAT. File length = current_size + 512.
Refused: `-o` names that neither vpc nor the protocol knows (`qemu:qemu-img.c:2654` for convert). A backing file cannot be given: vpc has no `backing_file` create option (`qemu:block/vpc.c:1200-1225`; message path `qemu:qemu-img.c:388`; the create path's refusal is in `block.c`: `unobserved`).

## base: qemu-img create -f vpc -o subformat=dynamic 64M
Computed from the code (arithmetic reproduced by a script; sizes agree with `qemu:tests/qemu-iotests/266.out:12-20`). current_size = orig_size = 67125248 (0x4004000; 131104 sectors), CHS 964/8/17, creator `qemu`.

| Offset | Size | Structure | Checksum field |
|---|---|---|---|
| 0 | 512 | footer copy, data_offset=512, type 3 | file offset 64 (depends on time and uuid) |
| 512 | 1024 | dynamic header: table_offset 1536, entries 33, block_size 2 MiB | file offset 548, value 0xfffff456 |
| 1536 | 512 | BAT: 33 entries = 0xFFFFFFFF (132 bytes), rest 0xFF | none |
| 2048 | 512 | end footer, identical to the copy | file offset 2112 |

File length 2560. Bitmap size of a block: 512 bytes.

## base: qemu-img create -f vpc -o subformat=fixed 64M
current_size 67125248, CHS 964/8/17, creator `qemu`, type 2, data_offset all ones. Data 0..67125247 (sparse, zeros); footer at 67125248, 512 bytes, checksum at file offset 67125312. File length 67125760. Source: `qemu:block/vpc.c:898-919,1035-1080`.

## base: qemu-img create -f vpc -o subformat=dynamic 100000000 bytes
- Without force_size: current_size 100061184 (0x5f6d000; 195432 sectors), CHS 958/12/17, creator `qemu`, 48 BAT entries, header checksum 0xfffff447 (offset 548); BAT at 1536 (512 bytes), end footer at 2048, length 2560.
- With `-o force_size=on`: current_size 100000256 (rounded to 512; 195313 sectors), CHS 65535/16/255, creator `qem2`, 48 entries, header checksum 0xfffff447, same offsets, length 2560.
- Also for comparison, 64M forced: current_size 67108864, `qem2`, 32 entries, header checksum 0xfffff457, length 2560.

## base: qemu-img create -f vpc -o subformat=fixed 100000000 bytes
- Without force_size: data 100061184 bytes, footer at 100061184, length 100061696, CHS 958/12/17, `qemu`.
- With force_size: data 100000256 bytes, footer at 100000256, length 100000768, CHS 65535/16/255, `qem2`.

## qemu-img convert -O vpc
- The target size option is set to the sum of source sectors * 512 (`qemu:qemu-img.c:2661-2662`), then the same create path runs (2753), so without force_size the target is CHS-rounded and larger than the source; the extra sectors are zeros.
- `-o subformat=..,force_size=..` are passed through (2653-2659). `-n` writes into an existing file, refused if it is smaller than the input (`qemu:qemu-img.c:2826-2837`), "output file is smaller than input file".
- `-c` is refused if the driver cannot compress (`qemu:qemu-img.c:2707-2712`; vpc has no compressed write, `qemu:block/vpc.c:1233-1255`).
- Zero handling: a new dynamic target reports zero init (`qemu:block/vpc.c:1178-1187`), so zero runs are not written (`qemu:qemu-img.c:2098-2103,1899-1917`); default minimum sparse run is 8 sectors (2257), so shorter zero runs inside data are written. A block is allocated when the first sector of it is written. A fixed target takes the file's zero init.
- `-S 0` (min_sparse 0): all sectors are written, zeros included (1899), so all blocks are allocated (the block layer path is not in the cache: order of blocks `unobserved`; normally ascending, and `-W` permits other orders).

## qemu-img resize
- vpc has no `bdrv_co_truncate` (`qemu:block/vpc.c:1233-1255`), for dynamic and fixed alike; `blk_truncate` (`qemu:qemu-img.c:4403`) therefore fails. The generic message is in `block/io.c`: `unobserved`.
- Before that: new size <= 0 refused (4377-4381); preallocation only when growing (4383-4388); smaller without `--shrink` refused with "Use the --shrink option to perform a shrink operation." (4389-4396).
- Without `-f vpc`, a fixed disk has no header at offset 0, is not probed as vpc (`qemu:block/vpc.c:193-198`) and would be handled as raw: a resize would then append beyond the footer. The raw driver's behaviour is `unobserved`.

## write: existing dynamic image (block allocation)
- Fixed: writes go straight to the file (`qemu:block/vpc.c:681-683`).
- Unallocated block (`get_image_offset` returns -1, `qemu:block/vpc.c:505-509`) -> `alloc_block` (561-606). New block position = `free_data_block_offset` (old end of data, normally where the end footer is), so blocks lie in first-write order, not in BAT order. Order on disk:
  1. bitmap of all 0xFF at that position, synced (580-586), overwriting the old end footer;
  2. footer at the new end, position + 2 MiB + bitmap size, synced (589-590, `rewrite_footer` 541-552);
  3. the BAT entry (position/512, 4 bytes), synced (595-597);
  4. the data, not synced (704-709). Data area is otherwise not zeroed.
- So the order is bitmap, footer move, BAT entry, data (not data before BAT). The footer copy at 0 is never rewritten; the end footer is written from the copy read at open (`s->footer`), so a differing end footer is replaced.
- Interrupted: after 1 there is no end footer (open still works from offset 0); after 2 an orphan block that the next open reuses, since the free offset comes from the BAT (417-430); after 3 an allocated block that reads zeros or old bytes. Which of these survive a power cut is `unobserved` beyond the sync calls.
- If 2 or 3 fails, the offset is rolled back (603-604) but the in-memory BAT entry stays set.
- First write to an already allocated block whose bitmap offset differs from the last one written: the whole bitmap is overwritten with 0xFF (519-530), destroying any sector-cleared bits without touching the sectors' data.
- Sectors of a new block that were not written read as whatever lies in the file there (zeros in a fresh file).
- A differencing image is written as a dynamic one; the parent is never consulted (below).

## check: open, footer choice
`qemu:block/vpc.c:252-321 vpc_open`; probe: `conectix` at offset 0 only (193-198), so a fixed image needs `-f vpc` (`qemu:docs/system/qemu-block-drivers.rst.inc:194`).
- 512 bytes read at offset 0 (289-293); failure: "Unable to read VHD header".
- Offset 0 begins `conectix`: that sector is the footer and the disk is handled as **dynamic**, whatever its type field says (265, 296). The end footer is never read, even if the copy is damaged or older. A bad copy with a good end footer is refused (no fallback).
- A fixed disk whose first data sector begins `conectix` is taken as a footer. With type 2 there, reads use pass-through (631) but open first reads a dynamic header at its data_offset.
- Otherwise the last 512 bytes are read (297-312); length < 512: "File too small for a VHD header". Cookie must be `conectix` and type == 2, else "invalid VPC image" (314-320). So a dynamic image with a destroyed offset-0 copy is refused.
- A 511-byte footer: the last-512 read starts one byte early, so a fixed image is refused; a dynamic image still opens from offset 0.
- Not checked: features, version, data_offset of a fixed disk, creator version, saved state, unique id.
- Differencing (type 4) and unknown types are opened as dynamic. No parent is opened; parent uuid, time, name and locators are never read (`qemu:block/vpc.c:102-133,354-453`); unallocated blocks read zeros and unset bitmap sectors read file bytes. Silent wrong data, not a refusal (candidate).

## check: footer checksum
- Computed over the chosen footer's 512 bytes with the field zeroed; mismatch: "Incorrect header checksum", -EINVAL, no repair and no other copy tried (`qemu:block/vpc.c:323-332`).
- The dynamic header checksum is **not** verified (354-366); more lenient than the checksum's definition (candidate).

## check: size calculation
- Start: sectors = C*H*S (`qemu:block/vpc.c:337-338`).
- CHS is used when creator app starts with `vpc ` or `qemu` (246-250), or `force_size_calc=chs` (341). Otherwise current_size/512 (rounded down) is used: `qem2`, `win `, `d2v `, `tap\0`, `CTXS`, `wa\0\0`, `vbox` and every unknown string (234-240, 343-346).
- current_size is also used if C*H*S == 65535*16*255 (even with `force_size_calc=chs`) or with `force_size_calc=current_size` (343).
- Option values: `current_size`, `chs`, else "Invalid size calculation mode: '...'" (200-217). Iotest `qemu:tests/qemu-iotests/146:59-159`.
- CHS is not compared with current_size: with a `vpc `/`qemu` creator a CHS below current_size cuts off the end; above it exposes bytes past the data (in a fixed image, the footer). C, H or S zero gives 0 sectors.
- More than 0xff000000 sectors: -EFBIG, no message set (348-352).
- File length of a fixed image is not compared with the size (candidate guard: truncated fixed image).

## check: dynamic header and block size
- Read at footer data_offset, taken unchecked (`qemu:block/vpc.c:355-360`), "Error reading dynamic VHD header"; magic `cxsparse` or "Invalid header magic" (362-366). Header data_offset, version and checksum are not checked.
- block_size must be a power of two and >= 512, else "Invalid block size N" (368-373). No upper limit beyond the 32-bit field. Iotest 088 pokes 0, 0x80 and 0x12345678 (`qemu:tests/qemu-iotests/088:48-54`).
- bitmap_size = ((block_size/(8*512))+511) & ~511 (374), integer division first: block_size 512, 1024 or 2048 gives bitmap_size **0**, so data is read from the BAT position itself (candidate: small blocks accepted and read one bitmap early).
- "Too many blocks" if total bytes / block_size > 0xFFFFFFFF (378-382).

## check: BAT
- entries*block_size < size: "Page table too small" (`qemu:block/vpc.c:384-389`). More entries than needed are accepted (lenient).
- entries > INT_MAX/4: "Max Table Entries too large" (391-397); the field goes into an `int` first (376). Large accepted values allocate up to about 2 GiB: "Unable to allocate memory for page table" (399-406).
- table_offset is unchecked (no alignment, range or overlap test); read of entries*4 bytes, "Error reading pagetable" (408-415). Whether a read past the end of file fails or gives zeros is in `block/io.c`: `unobserved`.
- Every entry not 0xFFFFFFFF, including those beyond the disk size: end = entry*512 + bitmap + block. The free offset is the maximum of these and the BAT end rounded to 512 (417-430).
- Free offset > file length: "block-vpc: free_data_block_offset points after the end of file. The image has been truncated." (432-443). Refuses the whole image for one bad entry.
- Not checked: duplicate entries, overlap with header, BAT, copy or footer (entry 0 makes a block start at the footer copy; reads return those bytes). Candidate guards.

## check: read path
- Fixed (footer type 2): file offset = disk offset (`qemu:block/vpc.c:631-633`); block status is DATA (740-745).
- Else per block: index = offset/block_size; index >= entries or entry 0xFFFFFFFF reads zeros (505-509, 642-643); else file offset = entry*512 + bitmap_size + offset in block (511-512, 639-656). Requests are split at block boundaries (640).
- Block status: ZERO for unallocated, DATA for allocated (728-778); `cluster_size` reported = block_size for non-fixed (608-618).

## check: sector bitmap
- Never read. Sectors with a clear bit return the file's bytes instead of zeros (`qemu:block/vpc.c:497-533,620-668`; comment 514-518). More lenient than a reader that honours the bitmap (candidate). Writes set all bits (519-530).

## check: qemu-img check and info
- vpc has no check function (`qemu:block/vpc.c:1233-1255`), so `qemu-img check` prints "This image format does not support checks" (`qemu:qemu-img.c:784`). Nothing is repaired; QEMU's only "repair" is the footer rewrite on allocation (above).
