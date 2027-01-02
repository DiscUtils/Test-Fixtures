# Trace: VirtualBox 7.2.24, VHDX backend (reader only)

Sources: `virtualbox` (7.2.24). Read from the code only; nothing was run. `unobserved` marks what the code does not settle.

## virtualbox:writer
There is no VHDX writer: create returns "not supported" (virtualbox:src/VBox/Storage/VHDX.cpp:1874 vhdxCreate), write to an image opened read-only returns "read only" and otherwise "not supported" (virtualbox:src/VBox/Storage/VHDX.cpp:2008 vhdxWrite). No resize, compact or repair.

## reader: open flags and probe
- Open without the read-only flag: "not supported" (virtualbox:src/VBox/Storage/VHDX.cpp:1714). The VD layer retries read-only only for access, sharing and lock errors, not for this one (virtualbox:src/VBox/Storage/VD.cpp:5590), so a caller must ask for read-only.
- Probe and open: file longer than the file identifier, signature `vhdxfile` at 0; nothing else there is checked, the creator string is ignored (virtualbox:src/VBox/Storage/VHDX.cpp:1776 vhdxProbe, virtualbox:src/VBox/Storage/VHDX.cpp:1731).

## reader: header selection
- Headers at 64 KiB and 128 KiB, each 4096 bytes. Valid = signature `head` and CRC-32C over 4096 bytes with its own checksum field zeroed. Header 2 is checked against its own saved checksum, the same way as header 1 (virtualbox:src/VBox/Storage/VHDX.cpp:1102, virtualbox:src/VBox/Storage/VHDX.cpp:1104, virtualbox:src/VBox/Storage/VHDX.cpp:1107).
- One valid: used. Both valid: the larger sequence number; **equal numbers: header 2**, with no comparison of contents (virtualbox:src/VBox/Storage/VHDX.cpp:1126). Neither: "both headers are corrupt" (virtualbox:src/VBox/Storage/VHDX.cpp:1120). A short read of one header leaves it invalid; the return code of the second read is overwritten by the header load.
- An earlier note was wrong: the claim that header 2 is checked against header 1's saved checksum with its own field not zeroed, so that header 1 is always used, is **wrong** for this pinned code. A `run` unit is not needed to decide it.

## reader: header version and log
- Header version must be 1, else "unsupported version" (virtualbox:src/VBox/Storage/VHDX.cpp:1042).
- Any non-zero log GUID is refused ("non empty log which is not supported") whether or not the log holds valid entries (virtualbox:src/VBox/Storage/VHDX.cpp:1036). No replay. Log version, log length, log offset, FileWriteGuid and DataWriteGuid are not checked. The log structures are declared but not parsed (virtualbox:src/VBox/Storage/VHDX.cpp:1020 vhdxLoadHeader).

## reader: region table
- Only region table 1 (192 KiB) is read, 64 KiB; no fallback to the copy at 256 KiB and no comparison (virtualbox:src/VBox/Storage/VHDX.cpp:1558 vhdxLoadRegionTable).
- Refused: wrong signature, CRC-32C over 64 KiB with the checksum zeroed, entry count over 2047 (virtualbox:src/VBox/Storage/VHDX.cpp:1589, virtualbox:src/VBox/Storage/VHDX.cpp:1596, virtualbox:src/VBox/Storage/VHDX.cpp:1600). The header reserved field is ignored.
- BAT and metadata regions not marked required are refused (virtualbox:src/VBox/Storage/VHDX.cpp:1623, virtualbox:src/VBox/Storage/VHDX.cpp:1636). An unknown required region is refused; an unknown optional one is ignored (virtualbox:src/VBox/Storage/VHDX.cpp:1643).
- Missing BAT region: refused (virtualbox:src/VBox/Storage/VHDX.cpp:1660). Missing metadata region: refused indirectly, as the block size stays 0 (virtualbox:src/VBox/Storage/VHDX.cpp:1663).
- Region offsets and lengths, alignment, overlaps and duplicate entries are not checked; a second BAT entry replaces the first, a second metadata entry is loaded again (virtualbox:src/VBox/Storage/VHDX.cpp:1558 vhdxLoadRegionTable).

## reader: metadata table
- Signature `metadata`, entry count at most 2047, table must fit the region length (virtualbox:src/VBox/Storage/VHDX.cpp:1409, virtualbox:src/VBox/Storage/VHDX.cpp:1413, virtualbox:src/VBox/Storage/VHDX.cpp:1417). Items are at region start + item offset, offset and length unchecked against the region (virtualbox:src/VBox/Storage/VHDX.cpp:1392 vhdxLoadMetadataRegion).
- For the six known item GUIDs, the IsUser, IsVirtualDisk and IsRequired flags must equal the built-in table (IsUser 0; IsVirtualDisk 0 for file parameters and parent locator, 1 for the others; IsRequired 1), except IsRequired of physical sector size (virtualbox:src/VBox/Storage/VHDX.cpp:1457, virtualbox:src/VBox/Storage/VHDX.cpp:1462, virtualbox:src/VBox/Storage/VHDX.cpp:1465). Refusing a correct file whose flags differ is stricter than the spec's reader rules.
- Unknown item: refused if required, else ignored (virtualbox:src/VBox/Storage/VHDX.cpp:1530). Duplicate items are read again, last wins. No check that all required items are present.
- Physical sector size and page 83 data are not read.

## reader: file parameters
- Item length exactly 8 (virtualbox:src/VBox/Storage/VHDX.cpp:1275). HasParent flag: "differencing image which is not supported" (virtualbox:src/VBox/Storage/VHDX.cpp:1290). LeaveBlocksAllocated and reserved bits are ignored.
- Block size checked after the whole region table: 1 MiB..256 MiB, power of two (virtualbox:src/VBox/Storage/VHDX.cpp:1663). A missing item gives 0 and is refused.

## reader: sizes and sector size
- Virtual disk size item length 8 (virtualbox:src/VBox/Storage/VHDX.cpp:1320); the value is not checked for sector multiple or a 64 TiB limit (virtualbox:src/VBox/Storage/VHDX.cpp:1313 vhdxLoadVDiskSizeMetadata). A size of 0 is refused through the BAT geometry (virtualbox:src/VBox/Storage/VHDX.cpp:1168).
- Logical sector size item length 4, value 512 or 4096 (virtualbox:src/VBox/Storage/VHDX.cpp:1359, virtualbox:src/VBox/Storage/VHDX.cpp:1669). It becomes the region block size reported to the caller (virtualbox:src/VBox/Storage/VHDX.cpp:1699 vhdxOpenImage). Whether the VD layer and frontends honour 4096: `unobserved`.

## reader: parent locator
A parent locator item is refused as "differencing image which is not supported", without reading it (virtualbox:src/VBox/Storage/VHDX.cpp:1523).

## reader: block allocation table
- Chunk ratio = 2^23 * logical sector / block size; entries = data blocks + (data blocks - 1) / ratio, data blocks = ceil(size / block) (virtualbox:src/VBox/Storage/VHDX.cpp:1162, virtualbox:src/VBox/Storage/VHDX.cpp:1163, virtualbox:src/VBox/Storage/VHDX.cpp:1171). No trailing sector bitmap entry is required (non-differencing count).
- The region must hold at least that many entries; larger is accepted (virtualbox:src/VBox/Storage/VHDX.cpp:1173).
- At open, a payload entry in state PARTIALLY_PRESENT (7) is refused (virtualbox:src/VBox/Storage/VHDX.cpp:1221). The check of sector bitmap entries is compiled out, so any state there is accepted (virtualbox:src/VBox/Storage/VHDX.cpp:1205). Reserved states 4 and 5 and reserved bits are not checked at open.

## reader: sector reads
- BAT index = block + block / ratio (virtualbox:src/VBox/Storage/VHDX.cpp:1971).
- NOT_PRESENT (0), UNDEFINED (1), ZERO (2), UNMAPPED (3): zeros (virtualbox:src/VBox/Storage/VHDX.cpp:1978).
- FULLY_PRESENT (6): file offset = bits 20..63 in MiB, plus the offset in the block; no range or alignment check, bits 3..19 ignored (virtualbox:src/VBox/Storage/VHDX.cpp:1986). Blocks may overlap; a block past end of file gives a read error at that access (exact code `unobserved`).
- States 4, 5, 7: "invalid parameter" at access, not at open (virtualbox:src/VBox/Storage/VHDX.cpp:1993).
- Reads beyond the disk size: "invalid parameter" (virtualbox:src/VBox/Storage/VHDX.cpp:1964).

## reader: facts of answers.md section 9
Confirmed: non-empty log, differencing and write access refused; only region table 1 read; BAT and metadata regions not marked required refused; flag refusals of known metadata items except IsRequired of physical sector size; PARTIALLY_PRESENT refused at open, sector bitmap check compiled out, states 4 and 5 give a read error. Corrected: the header 2 checksum claim (see header selection). Note: the BAT *entries* have no required flag; "BAT and metadata entries not marked required" means region table entries.

## Counts
Sections: 12. `unobserved` mentions: 3.
