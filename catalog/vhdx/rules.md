# Rules for `vhdx` records

**Version:** 1, frozen 2026-12-31. **Record format:** version 6. **Changes:** none yet.

A rule marked (user, date) is not reopened by a worker or reviewer. What has no such mark comes from the sources (`sources.json`).

## 0. Run facts
- Sources: as in `sources.json`: `ms-vhdx` revision 8.0 (2024-04-23, read on the web only), `hyperv-cmdlets`, `virtdisk-api` (web only), qemu v11.2.0, libvhdi 20261228,
  VirtualBox 7.2.24, 7-Zip 26.07. Authority: `ms-vhdx`, class `specification` (sections 1.7 and 2 normative; section 5 product notes).
- Cut-off: the first Windows release with VHDX (Windows Server 2012, creator "Microsoft Windows 6.2.9200.16384") and the first qemu release with a VHDX writer. The older releases
  have not been surveyed. BAT state 5 of the pre-release format 0.95 is out of scope (section 1).
- Variants: fixed, dynamic, differencing; logical sector 512 or 4096. A record says which by `requires` (`vhdx:type=...`, `vhdx:logical-sector=...`).
- Areas: `areas.tsv`. Owners of shared topics: the header's `LogGuid` and log offsets are LOG; `DataWriteGuid` against a child's `parent_linkage` is PARENT; chunk ratio and
  the position of sector bitmap entries in the BAT are BAT; the bitmap block's contents are BITMAP.

## 1. Scope
- What is valid: the specification decides, with the Windows reader (Hyper-V on Windows Server 2025) as reference reader. Two targets, `vhd` and `vhdx` (user, 2026-12-31).
- Forms outside the text that open readers take (what Windows does is in `candidates.tsv` and `readers.tsv`): two identical headers with equal sequence (Disk2vhd); BAT and Metadata region entries without Required (qemu); a
  fixed file whose BAT entries are all ZERO at offset 0 (qemu default).
- Out of scope: VHD Set (`.vhds`) and RCT/MRT change-tracking files, other formats (one candidate row each) (user, 2026-12-31); BAT state 5 of the 0.95 pre-release (the guard for a state no version defines is judged on its own) (user, 2026-12-31); VirtualBox as a run reader, its source a pointer only (user, 2026-12-31); full-disk encryption (user, 2026-12-31).

## 2. Writers and readers
- Reference writer: Hyper-V / virtdisk on Windows Server 2025 (`New-VHD`, `Convert-VHD`, `Resize-VHD`, `Optimize-VHD`, `Merge-VHD`, `Set-VHD`). Common writers: `qemu-img`
  (subformat `dynamic`, `fixed`, options `block_size`, `log_size`, `block_state_zero`), Disk2vhd. VirtualBox writes no VHDX.
- Debugging tools (never writers): `vhdiinfo`, 7-Zip listing, `qemu-img check` output.
- Reference reader: Windows (vhdmp). Working system not ours for valid images: Windows Server 2025 VM `corpus-server2025` by job. Outside readers for broken images: libvhdi and
  7-Zip (pure readers); `qemu-img check` is the checker and the only open reader that replays a log; VirtualBox reads fixed and dynamic without a log.
- Where qemu, libvhdi, VirtualBox and 7-Zip differ from the reference reader: `traces/` and `readers.tsv`.

## 3. Checker, log and reading
- Checker: `qemu-img check -r all -f vhdx <file>` (qemu v11.2.0). Its exit code on a sound file is 0 by the documentation.

| Verdict | `qemu-img check -r all` result | Windows `Test-VHD` |
|---|---|---|
| clean | exit 0, no "fixed" lines | True |
| repaired | exit 0 with corruptions fixed (a replayed log counts) | not available |
| problem left | exit 2 | False |
| stopped | exit 1 (open failed: headers, region table, metadata) | False |

- Results that do not follow the table: a dirty log read-only makes `check` without `-r` stop (exit 1).
- The log: replayed by the reader before other I/O (ms-vhdx 2.3.3); qemu replays on a read-write open and changes `FileWriteGuid` and `DataWriteGuid`, which breaks children; the
  image is kept from before any such open.
- Opening and reading: open the file (and its chain) read-only and read sector ranges of the virtual disk; no file system.
- Where the specification and the readers differ (`readers.tsv`, `traces/`), the order of truth decides.

## 4. Keys and build host
- Option keys (`keys.tsv`): `qemu-img:<option>`, `New-VHD:<parameter>` and the other cmdlets, `virtdisk:<field>`.
- Settings that look like actions: `Set-VHD -ParentPath`, `-PhysicalSectorSizeBytes`, `-ResetDiskIdentifier` rewrite metadata in place. Actions that look like settings: none known.
- Standard build host: Windows Server 2025 with Hyper-V; WSL Ubuntu 24.04 for qemu-img at v11.2.0 (built from the release tarball).
- Closed writer: the structures of a disk that Windows made are found in the finished file; the exact edits are in each record's `build`.

## 5. Field edits
- References (closed list, `locators.tsv`): header->log; region entry->region; metadata entry->item; locator entry->string; BAT entry->payload or bitmap block; log descriptor->file
  offset; parent locator->parent file.
- Values: little-endian integers; GUIDs in their on-disk byte order (first three fields swapped against the printed form); UTF-16LE strings. Stale derived values named in the
  record: CRC-32C of header, region table and log entry; the other header and region table copy; sequence numbers; counts and sizes; a parent's `DataWriteGuid`.
- Structures stored compressed: none.

## 6. Objects and granularity
- Objects of the variation table: the file (identifier, headers, region tables), the log, the virtual disk (metadata items), a virtual sector (BAT entry, payload, bitmap), the
  parent chain.
- What one case is: one mistake of a reader that one form on the disk shows.

## 7. Format-specific rulings
- A form that the text forbids, that no writer or cause leaves, and that the open readers accept: a VAL case (leniency) only if Windows accepts it and a writer or a hand-made file holds it; if Windows refuses, out or a guard by its limit. Windows Server 2025 was asked for each such form, and its answer is in the case's notes or in `candidates.tsv` (user, 2026-12-31).
- In doubt no case; components are tested, not combinations (rule book A3).
- MS-VHDX revisions before 8.0 are not used (user, 2026-12-31).
- qemu-img v11.2.0 is built from the full release tarball with Ubuntu's packages in WSL (user, 2026-12-31).

- **The files are the thing under test.** The store keeps them as they are (`container` none), and `place` is the name that each needs when the fixture is opened. Roles: `image` (the
  one to open), `parent`, `extent` (a later piece of a split disk), `decoy` (a file that a wrong reader takes for the parent).
- **The listing** is what was written (`designs.py`), never what a reader gave: a line for each MiB of content, one for a stretch of zeros (`zeros`) or of lost bytes (`errors`). Bytes
  without a line have no right value. Windows Server 2025 read every range; of zeros over 256 MiB it read the two ends.
- **Two right answers.** A disk that Windows reads and that a reader may refuse, such as one whose log waits (user, 2026-12-31), has `may_refuse` in the manifest, with the reason. A form that Windows reads and the text does not allow has one answer: it reads, and its basis is `agreed`. A disk that Windows refuses and that
  a reader may open (a lost part, a wrong checksum over sound fields) has `refuses` with an empty `lenient`: refused, or exactly the listing. `linux: ok` beside it only says that there is a listing.
- **Where Windows refuses the whole disk for one lost or senseless block**, that is the strict answer; the record's `expected` says what a reader gives that opens it.

## 8. Scoped view keys
None: the listing has only the common keys.
