# Trace: VirtualBox 7.2.24, VHD backend (writer, reader, repair)

Sources: `virtualbox` (7.2.24). Read from the code only; nothing was run. `unobserved` marks what the code read here does not settle.
"RW" means open without `VD_OPEN_FLAGS_READONLY`. The frontend's path from `VBoxManage` through Main to the VD layer is not in the cached files: `unobserved` beyond the VD and backend calls below.

## virtualbox:createmedium --format VHD
- `--size` is in MiB (times 1 MiB), `--sizebyte` in bytes (virtualbox:src/VBox/Frontends/VBoxManage/VBoxManageDisk.cpp:360). Default variant is Standard (dynamic); `--variant Fixed` adds Fixed (virtualbox:src/VBox/Frontends/VBoxManage/VBoxManageDisk.cpp:97).
- Guard: the VD layer refuses a size that is not a multiple of 512 bytes (virtualbox:src/VBox/Storage/VD.cpp:6052). The VHD backend has no minimum or maximum size check at create; it only checks the container type and arguments (virtualbox:src/VBox/Storage/VHD.cpp:1415 vhdCreate). Behaviour of a zero size or a size over 2 TiB: `unobserved` (the loader refuses a large BAT, virtualbox:src/VBox/Storage/VHD.cpp:783).
- PCHS and LCHS geometry passed by the caller are ignored; the backend derives its own (virtualbox:src/VBox/Storage/VHD.cpp:1177 vhdCreateImage, virtualbox:src/VBox/Storage/VHD.cpp:1202). Whether a later `SetPCHSGeometry` call replaces it (it changes only memory until the footer is rewritten, virtualbox:src/VBox/Storage/VHD.cpp:1967): `unobserved`.
- Geometry: sectors capped at 65535*16*255; at or above 65535*16*63 it is spt 255, heads 16; otherwise 17 spt with 4..16 heads, then 31, then 63 (virtualbox:src/VBox/Storage/VHD.cpp:1013 vhdSetDiskGeometry). Cylinders are truncated, so C*H*S can be smaller than the size.
- Footer: cookie `conectix`, features 2, version 0x00010000, timestamp = now minus 946684800 s, creator `vbox`, creator version `VBOX_VERSION`, creator OS `Wi2k` (`Mac ` on macOS), original size = current size, disk type, checksum = one's complement of the byte sum, unique ID = the image UUID (virtualbox:src/VBox/Storage/VHD.cpp:1208, virtualbox:src/VBox/Storage/VHD.cpp:279 vhdChecksum).
- No block-size, subformat or alignment option exists for VHD: the block size is fixed at 2 MiB (virtualbox:src/VBox/Storage/VHD.cpp:1092 vhdCreateDynamicImage).

## virtualbox:createmedium --format VHD --variant Fixed
- Data area of exactly the disk size, then the footer; file length = size + 512, allocated with `vdIfIoIntFileSetAllocationSize` (virtualbox:src/VBox/Storage/VHD.cpp:1235). Sparseness of the allocation: `unobserved`.
- Footer data offset is all ones, disk type 2; no copy at offset 0 (virtualbox:src/VBox/Storage/VHD.cpp:1177 vhdCreateImage).

## virtualbox:createmedium --format VHD --variant Standard
- Order of writes: (1) zeros over the whole initial length, (2) dynamic header at 512, (3) BAT, (4) footer at the end, (5) footer copy at offset 0 (virtualbox:src/VBox/Storage/VHD.cpp:1134, virtualbox:src/VBox/Storage/VHD.cpp:1159, virtualbox:src/VBox/Storage/VHD.cpp:1092 vhdCreateDynamicImage).
- Layout: footer copy 0..512, dynamic header 512..1536, BAT at 1536 with ceil(size / 2 MiB) entries (virtualbox:src/VBox/Storage/VHD.cpp:1114), rounded up to whole sectors; then the footer.
- BAT entries are 0xFFFFFFFF; only the entries are written, so the padding to the sector end stays zero (virtualbox:src/VBox/Storage/VHD.cpp:1123).
- Dynamic header: cookie `cxsparse`, data offset all ones, table offset 1536, version 0x00010000, max table entries, block size 0x00200000, checksum; parent fields zero (virtualbox:src/VBox/Storage/VHD.cpp:1151).

## virtualbox:createmedium --diffparent (VHD differencing)
- Disk type 4; two parent locators are reserved after the BAT: `W2ku` then `W2ru`, each data space 1024 (bytes, not sectors), so the data area starts 2048 bytes after the BAT sectors (virtualbox:src/VBox/Storage/VHD.cpp:1077, virtualbox:src/VBox/Storage/VHD.cpp:1127). No `Wi2r`, `Wi2k` or Mac locator is created.
- The VD layer then sets parent UUID (the parent footer's unique ID), parent timestamp (the parent file's modification time) and parent file name (virtualbox:src/VBox/Storage/VD.cpp:6501, virtualbox:src/VBox/Storage/VD.cpp:6508); the header is rewritten when the image is flushed (virtualbox:src/VBox/Storage/VHD.cpp:437 vhdDynamicHeaderUpdate).
- Header parent name: only the last path component, UTF-16 big-endian, at most 511 bytes, no terminator written (virtualbox:src/VBox/Storage/VHD.cpp:463, virtualbox:src/VBox/Storage/VHD.cpp:298 vhdFilenameToUtf16). A shorter later name leaves the old tail in the field (from the code).
- Locator data: `W2ku` = absolute path (`RTPathAbs`), `W2ru` = path relative to the child, both UTF-16 little-endian, data length without terminator; separators and root form are the host's, even on Linux (virtualbox:src/VBox/Storage/VHD.cpp:380, virtualbox:src/VBox/Storage/VHD.cpp:398). Byte form on a given host: `unobserved`.

## base: VBoxManage createmedium --format VHD --size 64
Dynamic (default variant); file length 2560 bytes.

| Offset | Size | Structure |
|---|---|---|
| 0 | 512 | footer copy |
| 512 | 1024 | dynamic header (table offset 0x600, data offset all ones, 32 entries, block 2 MiB) |
| 1536 | 512 | BAT: 128 bytes of 0xFF, 384 bytes of zero |
| 2048 | 512 | footer |

- Footer: data offset 512, disk type 3, sizes 0x04000000, geometry 963/8/17 (963*8*17 = 130968 sectors, fewer than the 131072 of the size), checksum per footer; timestamp and unique ID differ per run (virtualbox:src/VBox/Storage/VHD.cpp:1013 vhdSetDiskGeometry, virtualbox:src/VBox/Storage/VHD.cpp:1092 vhdCreateDynamicImage, virtualbox:src/VBox/Storage/VHD.cpp:1208). Header checksum: one's complement byte sum over 1024 bytes. Creator version value: `unobserved` (generated at build).

## base: VBoxManage createmedium --format VHD --size 64 --variant Fixed
File length 67109376 bytes: data 0..0x04000000, footer at 0x04000000 (data offset all ones, disk type 2, sizes 0x04000000, geometry 963/8/17, creator `vbox`) (virtualbox:src/VBox/Storage/VHD.cpp:1177 vhdCreateImage, virtualbox:src/VBox/Storage/VHD.cpp:1235). No dynamic header or BAT.

## virtualbox:block-allocation (dynamic and differencing writes)
- A write to an unallocated block that is not a whole block returns "block free" with pre- and post-read sizes (virtualbox:src/VBox/Storage/VHD.cpp:1696). The VD layer reads the rest from the parent or zeros and writes the full block (virtualbox:src/VBox/Storage/VD.cpp:2491 vdWriteHelperStandardAssemble).
- Unless `HONOR_SAME` is set, data equal to what the chain already returns is not written, so zeros written to an unallocated block of a base image allocate nothing (virtualbox:src/VBox/Storage/VD.cpp:2322).
- New block: placed at the old footer offset; order is sector bitmap (whole sectors), data, BAT entry, footer after the block (virtualbox:src/VBox/Storage/VHD.cpp:1720, virtualbox:src/VBox/Storage/VHD.cpp:1797). No flush or barrier between them, so a crash can leave a BAT entry and no footer at the end. Bits are set only for the sectors written by this request (a full block in the VD path).
- No alignment of blocks: offsets follow the previous end, so data blocks are sector aligned only (first block at byte 2048 in the base above).
- Writes to an allocated block: data first, then the bitmap only if a bit changed (virtualbox:src/VBox/Storage/VHD.cpp:1655 vhdWrite).
- Flush and close of a dynamic image rewrite the BAT, then the header if marked, then the footer at offset 0 and at the end (virtualbox:src/VBox/Storage/VHD.cpp:524 vhdFlushImage, virtualbox:src/VBox/Storage/VHD.cpp:496 vhdUpdateFooter). The two footer copies therefore become identical at any RW close.

## virtualbox:clonemedium
- Copies through `VDCopy`/`VDCopyEx`; ranges no image holds return "block free" and are not written (virtualbox:src/VBox/Storage/VD.cpp:7195 VDCopyEx, virtualbox:src/VBox/Storage/VD.cpp:2149). The new image gets VirtualBox's own footer and header as in `createmedium`. UUID handling in Main: `unobserved`.

## virtualbox:modifymedium --resize (VHD)
- Guards: smaller size is refused (shrink not supported), fixed images are refused, equal size changes nothing (virtualbox:src/VBox/Storage/VHD.cpp:2573 vhdResize).
- New entry count = ceil(size / block). New data start = BAT offset + BAT bytes rounded to 512; parent locator data after the BAT is not considered (virtualbox:src/VBox/Storage/VHD.cpp:2597), so a grown BAT of a differencing disk can overwrite locator data (from the code, `unobserved`).
- If the lowest allocated block does not start exactly there, blocks are moved to the end of the file, the old area is zeroed and their BAT entries updated; `new - old` is unsigned, so a data start below the old one (a foreign layout with a gap) relocates up to all allocated blocks (virtualbox:src/VBox/Storage/VHD.cpp:2617).
- The BAT is first written in host byte order (little-endian on x86), then rewritten big-endian by the flush; a crash between leaves a swapped BAT (virtualbox:src/VBox/Storage/VHD.cpp:2720, virtualbox:src/VBox/Storage/VHD.cpp:524 vhdFlushImage).
- Footer current size and geometry change, original size does not; dynamic header entry count is rewritten and its parent timestamp becomes the in-memory value, which open never loads (0) (virtualbox:src/VBox/Storage/VHD.cpp:2740, virtualbox:src/VBox/Storage/VHD.cpp:437 vhdDynamicHeaderUpdate).

## virtualbox:modifymedium --compact (VHD)
- Refused: read-only, fixed. Nothing to do when no block is allocated (virtualbox:src/VBox/Storage/VHD.cpp:2355 vhdCompact).
- Refuses (invalid state) when a block is off the stride or two entries map to one slot; the slot index is `(entry - lowest) / sectors per block`, without the bitmap sector (virtualbox:src/VBox/Storage/VHD.cpp:2432). Layouts with gaps or 4096-block counts: `unobserved`.
- A block whose data (not bitmap) is all zero is freed, with no parent comparison (virtualbox:src/VBox/Storage/VHD.cpp:2461). On a differencing image this exposes parent data where the child held zeros (from the code, `unobserved` at run).
- A non-zero block equal to the parent's data is freed when a parent reader is supplied (virtualbox:src/VBox/Storage/VHD.cpp:2473). The sector bitmap is not consulted.
- Blocks from the end are moved into the holes, and only then is the file truncated (virtualbox:src/VBox/Storage/VHD.cpp:2501, virtualbox:src/VBox/Storage/VHD.cpp:2530). If the freed blocks are all at the end, nothing moves and the file is not shortened.

## reader: probe and open (footer location)
- Probe: file of at least 512 bytes, `conectix` at size-512, else at offset 0 (virtualbox:src/VBox/Storage/VHD.cpp:1321 vhdProbe).
- Open reads the footer at size-512; size need not be a multiple of 512. If the cookie is absent there but present at offset 0 the result is "image corrupted", otherwise "invalid header" (virtualbox:src/VBox/Storage/VHD.cpp:846 vhdOpenImage). The offset-0 copy is never used to read, and never compared with the end footer.
- A 511-byte footer (read at size-512 finds the cookie at byte 1) is therefore "corrupted" when the offset-0 copy exists, else invalid; a fixed image of that kind is refused.
- VD layer: "corrupted" on a RW open calls repair and reopens; on a read-only open it fails (virtualbox:src/VBox/Storage/VD.cpp:5565, virtualbox:src/VBox/Storage/VD.cpp:5584).
- **Destructive failure path:** a failed RW open calls `vhdFreeImage(pImage, false)`, which flushes; with no BAT loaded this writes the in-memory footer copy at size-512 (virtualbox:src/VBox/Storage/VHD.cpp:571 vhdFreeImage, virtualbox:src/VBox/Storage/VHD.cpp:496 vhdUpdateFooter). Before the footer is accepted, or for an unknown disk type, that copy is all zero apart from its checksum, so the last 512 bytes are overwritten. From the code; needs a `run` confirmation.

## reader: footer fields
- Not checked on open: checksum, features, format version, data offset sanity, original size, creator, saved state (virtualbox:src/VBox/Storage/VHD.cpp:846 vhdOpenImage). A wrong checksum is accepted; a RW close recomputes it.
- Disk type 2, 3, 4 accepted; any other value: "not implemented" (virtualbox:src/VBox/Storage/VHD.cpp:907, virtualbox:src/VBox/Storage/VHD.cpp:917).
- Size = current size (not original, not geometry) (virtualbox:src/VBox/Storage/VHD.cpp:922). Not checked for sector multiple, zero or a relation to the file length; a fixed image whose size exceeds the file is not refused at open (reads then fail or return short: `unobserved`).
- Geometry is taken as PCHS from the footer (zero cylinders = "not set").
- UUID = the 16 bytes of unique ID, as stored.

## reader: dynamic header
- Read at the footer's data offset. Only the cookie is checked (error "invalid parameter") (virtualbox:src/VBox/Storage/VHD.cpp:761). **Checksum, header version and the header's data offset are not checked on open**; the checksum is checked only when the header is rewritten (virtualbox:src/VBox/Storage/VHD.cpp:450).
- Block size: refused if 0, not a multiple of 512, below 256 KiB or above 1 GiB (virtualbox:src/VBox/Storage/VHD.cpp:774, virtualbox:src/VBox/Storage/VHD.cpp:775). A power of two is not required, more than the defining text allows.
- Entry count: refused if 0 or entries*block/512 > 2^32 - 2 (virtualbox:src/VBox/Storage/VHD.cpp:783). **No check that the entries cover the current size**; reading beyond them indexes past the BAT (guard candidate, virtualbox:src/VBox/Storage/VHD.cpp:1573). More entries than needed are accepted.
- Bitmap size = sectors per block / 8 (truncated) and its sectors are rounded up from that (virtualbox:src/VBox/Storage/VHD.cpp:742 vhdLoadDynamicDisk). For a block of a number of sectors not divisible by 8, the last bits lie outside the buffer length (guard candidate).
- Table offset is used unchecked (virtualbox:src/VBox/Storage/VHD.cpp:812); a short read fails the open.
- Differencing: only the parent UUID is read (virtualbox:src/VBox/Storage/VHD.cpp:840). Parent name, locators, timestamp are never read; the parent path comes from the caller (VirtualBox media registry). A dynamic header of a type-3 disk may hold parent fields without effect.

## reader: sector reads
- Fixed: the file is read at the disk offset (virtualbox:src/VBox/Storage/VHD.cpp:1534 vhdRead).
- BAT entry 0xFFFFFFFF: block free. Any other entry is taken as a sector offset without range checks; reads clipped to the block (virtualbox:src/VBox/Storage/VHD.cpp:1568, virtualbox:src/VBox/Storage/VHD.cpp:1573). Two entries may point to one block; no check at open.
- The bitmap is honoured for **dynamic and differencing** images: most significant bit = first sector; a clear bit means "block free" (virtualbox:src/VBox/Storage/VHD.cpp:1592, virtualbox:src/VBox/Storage/VHD.cpp:1629). In a dynamic image a clear bit therefore reads as zeros even if the file holds data. Padding bits past the block's sectors are not examined.
- Block free is filled from the next parent image in the chain, else zeros (virtualbox:src/VBox/Storage/VD.cpp:1656 vdDiskReadHelper). Chain and UUID match checks are the caller's: `unobserved`.

## check: footer missing or wrong cookie at end
Repair (run by a RW open, or `VDRepair`): takes the offset-0 copy, "Missing footer structure, using backup", and writes it at size-512, overwriting the last 512 bytes whatever they hold (a truncated file loses them); dynamic types also rewrite offset 0 (virtualbox:src/VBox/Storage/VHD.cpp:2750 vhdRepair, virtualbox:src/VBox/Storage/VHD.cpp:2837). Neither cookie: "repair impossible". The same open as in the destructive failure path above has already written a zeroed footer at size-512 first. Dry run writes nothing.

## check: footer checksum
Wrong sum: "Checksum is invalid ... repairing"; the recomputed footer is written at the end and, for dynamic types, at offset 0 (virtualbox:src/VBox/Storage/VHD.cpp:2854). The end footer is trusted; a differing offset-0 copy is silently replaced only when a repair of the footer is triggered. Open itself does not detect it.

## check: disk type
Unknown type reports "not supported", but the `break` leaves only the `switch`, so checking goes on as a fixed disk; if a footer repair is also pending, its write replaces the error code and the repair returns success (virtualbox:src/VBox/Storage/VHD.cpp:2870).

## check: dynamic header offset and checksum
- Header past the end of file: repair impossible (virtualbox:src/VBox/Storage/VHD.cpp:2885). No cookie check.
- Wrong checksum: header rewritten with the recomputed sum (virtualbox:src/VBox/Storage/VHD.cpp:2911).

## check: block allocation table bounds
- Table not inside the file: repair impossible (virtualbox:src/VBox/Storage/VHD.cpp:2922). Block length used = block size + block size/512/8 (bitmap bytes, not rounded to sectors) (virtualbox:src/VBox/Storage/VHD.cpp:2920). Block size 0 divides by zero later (guard candidate). `offBat` overflow and entry count are not bounded (guard candidate).

## check: block outside the file
Entry whose block ends beyond the file: cleared to 0xFFFFFFFF (virtualbox:src/VBox/Storage/VHD.cpp:2978). Data is lost silently apart from the message.

## check: block intersects footer
Entry that ends past size-512: the footer is moved behind the block (file grows) (virtualbox:src/VBox/Storage/VHD.cpp:2985). Only `fRepairBat` is set, so the BAT is rewritten but the footer is written only if a footer repair is also set: the move is not written otherwise (from the code, `unobserved`).

## check: block referenced twice
Second reference cleared, found by the slot `(entry - lowest) / (block length / 512)` in a bit set of entry-count bits (virtualbox:src/VBox/Storage/VHD.cpp:2961, virtualbox:src/VBox/Storage/VHD.cpp:2994). A slot number at or above the entry count (sparse layout) writes past the bit set (guard candidate). Overlapping blocks that fall into different slots are not found.

## check: consistent image
"VHD image is in a consistent state, no repair required" when no flag is set (virtualbox:src/VBox/Storage/VHD.cpp:3005). Not checked at all: footer against copy, parent fields, locators, bitmaps.

## Counts
Sections: 23. `unobserved` mentions: 14.
