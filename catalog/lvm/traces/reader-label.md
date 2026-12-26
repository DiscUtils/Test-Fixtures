# Reader trace: lvm2 v2_03_44 label scan, PV header and pvck headers (reader-label)

Pointers are `lvm2:<path>:<line> <symbol>` at tag v2_03_44. A `~` marks an approximate line (read by range); functions are exact. Linux, thin-provisioning-tools and vdo are not used by this area.

## check: label scan window (LVM-LABEL-001, LVM-LABEL-002, LVM-LABEL-003, LVM-LABEL-004, LVM-LABEL-008, LVM-INV-LABEL-001)
- `_find_lvm_header` loops `sector` from start_sector while `sector < start_sector + LABEL_SCAN_SECTORS` (4), step one 512-byte sector: lvm2:lib/label/label.c:285 _find_lvm_header; sizes lvm2:lib/label/label.h:27 LABEL_SIZE (512), LABEL_SCAN_SIZE 2048, LABEL_SCAN_SECTORS 4.
- Sectors 0, 1, 2, 3 are scanned. A label at sector 4 is never looked at: not found, the device is not a PV, no error: lvm2:lib/label/label.c:285 loop bound.
- Guard: `if (sector*512 >= headers_buf_size) break` ends the loop early on a short buffer: lvm2:lib/label/label.c:288 headers_buf_size break. The scan buffer size for an image shorter than 2048 bytes is `unobserved`.
- Sector size: positions are in 512-byte units whatever the device logical sector size, so a label stays at byte sector*512 on a 4096-byte device: lvm2:lib/label/label.c:285 (no sector-size term). Block-layer behaviour on a 4096 device is `unobserved`.
- Writer bound: label_write refuses when `LABEL_SIZE + (sector << 9) > LABEL_SCAN_SIZE`, error "Label sector %llu beyond range", returns 0. Sectors 0..3 are writable, 4 is refused: lvm2:lib/label/label.c:191 label_write. pvck's `--labelsector` is only a read/repair argument: lvm2:tools/pvck.c:3069 labelsector.
- Default writer sector is 1: lvm2:lib/metadata/metadata.c:1444 DEFAULT_LABELSECTOR. label_write sets `sector_xl = sector`, `offset_xl = sizeof(label_header) = 32`, and crc over offset_xl to the end of the 512 bytes: lvm2:lib/label/label.c:199-206 label_write.
- The rest of the label sector after pv_header, lists and extension is zero (buffer memset 0, `_text_write` fills only the headers): lvm2:lib/label/label.c:~197 memset; lvm2:lib/format_text/text_label.c:104 _text_write.

## check: label header validation per sector (LVM-INV-LABEL-002, LVM-INV-LABEL-003, LVM-INV-LABEL-005, LVM-INV-LABEL-007, LVM-LABEL-017, LVM-LABEL-018)
Per scanned sector, in order: lvm2:lib/label/label.c:293-335 _find_lvm_header.
- id equals "LABELONE" (8 bytes)? If so:
  - a label already `found`: error "Ignoring additional label on %s at sector %llu" (logged before the other checks).
  - `sector_xl != sector`: warning "Label for sector N found at sector M - ignoring", `continue`, not counted as found: lvm2:lib/label/label.c:298.
  - crc32(INITIAL_CRC) over offset_xl to the end of the 512 bytes != crc_xl: very-verbose "Label checksum incorrect on %s - ignoring", `continue`: lvm2:lib/label/label.c:304-305. A flipped byte in the unused tail takes this path (LVM-INV-LABEL-003).
  - `found` already: `continue` (first label wins).
- Then, for the sector (also when the id did NOT match), each labeller's `can_handle` is called. `_text_can_handle` is only `memcmp(lh->type, "LVM2 001", 8)`: it checks neither id, sector nor crc: lvm2:lib/format_text/text_label.c:27 _text_can_handle. Consequences:
  - id changed by one byte, type intact (LVM-INV-LABEL-005): the id branch is skipped, can_handle accepts, the sector IS found and read by `_text_read`; sector_xl and crc are not checked. Only with the type also wrong is it not a label.
  - id, sector and crc good, type not "LVM2 001" (LVM1 001, zeros): no labeller handles it, sector not a label, PV not recognised (LVM-INV-LABEL-007): lvm2:lib/label/label.c:322 labeller loop.
  - id good, sector_xl or crc bad, type good: rejected, because the `continue` skips the labeller loop.
  - a second sector accepted by can_handle when `found`: error "Ignoring additional label", `continue`, first stays (LVM-LABEL-017): lvm2:lib/label/label.c:322-330.
- Stale label with bad sector_xl followed by a valid one in a later sector: the stale one is skipped uncounted, the later one is found, no "additional label" error for it (LVM-LABEL-018, LVM-INV-LABEL-002).
- The found sector is returned in `*label_sector`: lvm2:lib/label/label.c:~333.
- No label found: `is_lvm_device=0`, cached pvid cleared, no error: lvm2:lib/label/label.c:393-414 _process_block. Found: `_text_read` is called: lvm2:lib/label/label.c:429.

## check: label_read_pvid fast path (LVM-LABEL-023)
- Reads the first 4096 bytes and looks only at `buf + SECTOR_SIZE`, sector 1: lvm2:lib/label/label.c:1500 label_read_pvid.
- id != LABELONE, or type != "LVM2 001" (wipefs -a clears only the type): "Not an lvm device", `has_pvid` 0, returns 1 (not an error): lvm2:lib/label/label.c:1527 label_read_pvid.
- A label in sector 0, 2 or 3 gives no pvid here; the full scan still finds it. The code after the type check is `unobserved`.

## check: pv_header layout, label_check_pv_layout (LVM-INV-LABEL-008, LVM-INV-LABEL-009, LVM-LABEL-005, LVM-LABEL-006)
- `pv_offset = offset_xl`; `pv_offset > LABEL_SIZE - sizeof(pv_header)` (512-40 = 472): error "Invalid pv_header offset %u on %s.", return 0: lvm2:lib/format_text/text_label.c:449-463 label_check_pv_layout. 472 passes, 473 fails.
- No lower bound: offset_xl 0..31 passes and lvm2 reads the pv_header at that offset (overlapping the label header). pvck reports "label_header.offset expected 32": lvm2:tools/pvck.c:690 _check_label_header.
- Data-area list: disk_locn entries (16 bytes) until a zero offset or the sector end; past label_end: error "Disk areas overflow label on %s.", return 0. Metadata-area list likewise: "Metadata areas overflow label on %s.": lvm2:lib/format_text/text_label.c:~470-489 label_check_pv_layout.
- The extension pointer is set only if `sizeof(pv_header_extension)` fits before label_end: lvm2:lib/format_text/text_label.c:~491 label_check_pv_layout.
- Failure fails `_text_read`; the PV is then not cached with metadata (reader-mda trace, "check: label scan finds the PV label").

## check: _text_read, PV UUID, areas, extension (LVM-LABEL-005, LVM-LABEL-006, LVM-LABEL-012)
- pv_uuid (32 bytes) tested with `id_valid`; invalid: error "Invalid PV UUID on %s.", return 0: lvm2:lib/format_text/text_label.c:~520 _text_read. The accepted alphabet is `unobserved` (lvm2:lib/uuid/uuid.c not read).
- The device is added to lvmcache as an orphan (vgid FMT_TEXT_ORPHAN_VG_NAME) by `lvmcache_add`. If another device already holds the same PVID, this device goes into the duplicates list, `is_duplicate` is set, `lvmcache_add` returns NULL and `_text_read` fails; at the end of label_scan the duplicates are compared and `_text_read` is called again for the preferred one: lvm2:lib/format_text/text_label.c:~528-545 _text_read (comment). The preference rules are `unobserved` (lvmcache.c duplicates code not read).
- `device_size_xl` goes to `lvmcache_set_device_size`; old das, mdas and bas are deleted; data areas added until a zero offset; metadata areas added until a zero offset, the first two numbered mda 1 and 2: lvm2:lib/format_text/text_label.c:~548-580 _text_read.
- Extension: used only if the pointer fits and `version != 0`; version 0 skips it (no ext_version, no flags, no boot-loader areas). A version other than PV_HEADER_EXTENSION_VSN only logs "Found pv_header_extension version" and is still read; the constant's value is `unobserved`. Version and flags are stored verbatim by `lvmcache_set_ext_version` and `lvmcache_set_ext_flags`: lvm2:lib/cache/lvmcache.c:2903-2917; lvm2:lib/format_text/text_label.c:~585-605 _text_read. Which flag bits are interpreted and who reads them is `unobserved`.
- Boot-loader areas are read from the extension until a zero offset: same function.
- No mdas: "Scanning %s found no mdas", return 1: lvm2:lib/format_text/text_label.c:~610 _text_read. With mdas the text is scanned (reader-mda trace). A PV whose text names no VG stays an orphan.
- Writer: `_text_write` sets the type, device size and uuid, then the da list, mda list and extension, each list ended by a zero disk_locn. `_da_setup` refuses with "no space for area list terminator in PV label" if the terminator does not fit: lvm2:lib/format_text/text_label.c:104 _text_write; lvm2:lib/format_text/text_label.c:~40 _da_setup.

## pvck: --dump headers entry and exit
- `--dump` stats the argument. A regular file uses a devicefile reader (`get_devicefile`), a block device `setup_device` and `dev_cache_get`. A failed stat gives "Cannot access %s." and neither gives "Cannot use %s: %s.", both `ECMD_FAILED`: lvm2:tools/pvck.c:3118-3150 pvck_single (~).
- `labelsector` defaults to 1; `--labelsector N` replaces it, with no scan and no upper bound check: lvm2:tools/pvck.c:3069,3079-3080.
- For a block device the first 4096 bytes are read ("Failed to read the first 4096 bytes of device %s.") and the filters tested ("Cannot use %s: %s."), `ECMD_FAILED` on failure: lvm2:tools/pvck.c:~3140-3170.
- `--dump headers` calls `_dump_headers`. An unknown dump value logs "Unknown dump value." and fails. A zero return gives `ECMD_FAILED`, non-zero `ECMD_PROCESSED`: lvm2:tools/pvck.c:3170-3196. The numeric exit codes are `unobserved` (tools/errors.h not read).
- `_dump_headers` prints the label and pv_header fields and checks them. `!mda_count` logs "zero metadata copies" and returns 1 (success). Otherwise mda_header 1, and 2 if its offset is set, are dumped and checked. If both mda checksums are non-zero and differ: "CHECK: mdas have different raw_locn[0].checksum values" (a CHECK line, not counted as bad). Any bad: error "Found bad header or metadata values.", return 0: lvm2:tools/pvck.c:1425-1466 _dump_headers.

## pvck: label_header checks
pvck reads exactly one sector, `labelsector*512` (`_read_bytes`); failure prints "CHECK: failed to read label_header at %llu" and returns 0: lvm2:tools/pvck.c:1076 _dump_label_and_pv_header. It does not scan. `_check_label_header` runs five checks, none exits early, each prints and counts: lvm2:tools/pvck.c:664-705 _check_label_header.
- id != "LABELONE": "CHECK: label_header.id expected LABELONE" (:668).
- sector_xl != labelsector: "CHECK: label_header.sector expected N" (:677).
- crc over offset_xl to byte 512 differs: "CHECK: label_header.crc expected 0x%x" (the computed value) (:682).
- offset_xl != 32: "CHECK: label_header.offset expected 32" (:690). Offsets 33..472 are valid for lvm2 but flagged by pvck (LVM-INV-LABEL-009).
- type != "LVM2 001": "CHECK: label_header.type expected LVM2 001" (:~697).
- `found_label` is set when id and type are both good; any failure returns 0 and the caller counts `bad++`. The pv_header is then read at the fixed `labelsector*512 + 32`, not at offset_xl: lvm2:tools/pvck.c:1100-1115 _dump_label_and_pv_header.
- `_check_pv_header`: pv_uuid not in id format (`id_read_format_try`): "CHECK: pv_header.pv_uuid invalid format": lvm2:tools/pvck.c:~719-735.
- Disk areas and metadata areas are listed from pv_header+40 until a zero offset, with "CHECK: problem with pv_header.disk_locn[%d] offset calculation" as a sanity message: lvm2:tools/pvck.c:1120-1170. The mda1 page-size warning details, mda2, the extension print and the function's return value after line ~860 are `unobserved` (not read).

## pvck: mda_header checks
- `_check_mda_header`: checksum (crc over bytes 4..511), magic, version, `start` against the disk_locn offset, `size` against the disk_locn size; each prints "CHECK: mda_header_%u.<field> ..." and counts, `found_header` when the magic is good: lvm2:tools/pvck.c:742-800 _check_mda_header. pvck tests size for equality; the lvm2 reader tests only size < 512 (reader-mda trace).
- `_dump_raw_locn`: "offset larger than metadata area size", "raw_locn[1] for precommit not empty", "size larger than metadata area size"; RAW_LOCN_IGNORED returns early: lvm2:tools/pvck.c:~810-900 _dump_raw_locn.

## unobserved summary
id_valid alphabet; PV_HEADER_EXTENSION_VSN value; interpreted ext flag bits; ECMD exit code numbers; duplicate-PV preference; scan buffer for images under 2048 bytes; pvck `_dump_label_and_pv_header` after ~line 860; 4096-byte device behaviour.
