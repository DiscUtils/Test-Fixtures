# Rules for `vhd` records

**Version:** 1, frozen 2026-12-31. **Record format:** version 6. **Changes:** none yet.

A rule marked (user, date) is not reopened by a worker or reviewer. What has no such mark comes from the sources (`sources.json`).

## 0. Run facts
- Sources: as in `sources.json`: `vhd-spec` 1.0 (Microsoft, 2006, read on the web only), `hyperv-cmdlets`, `virtdisk-api`, `azure-vhd`, `disk2vhd` (web only), qemu v11.2.0,
  libvhdi 20261228, blktap v4.0.8, VirtualBox 7.2.24, 7-Zip 26.07. Authority: `vhd-spec`, class `specification`.
- Cut-off: the specification's own oldest forms (Virtual PC 2004 and earlier: 511-byte footer, absolute-only locators) are candidates. The older releases of the open writers
  have not been surveyed.
- Variants: fixed, dynamic, differencing; a record says which by `requires` (`vhd:type=fixed|dynamic|differencing`).
- Areas: `areas.tsv`; `SIZE` stays only for cases without a structure of their own, footer fields are FOOTER (user, 2026-12-31); split disks are area `SPLIT`. Owners of shared topics: the footer copy at offset 0 is FOOTER; CHS geometry against current size is SIZE; a block's bitmap bits are BITMAP even when the
  block was placed by BAT; the parent's identity fields in the dynamic header are PARENT.

## 1. Scope
- What is valid: the specification decides, with the Windows reader (Hyper-V on Windows Server 2025) as reference reader. Two targets, `vhd` and `vhdx` (user, 2026-12-31).
- Forms outside the text that open-source readers take (what Windows does is in `candidates.tsv` and `readers.tsv`): a 511-byte footer; a footer copy that differs from the end footer; a dynamic header `Data Offset` other than
  all ones; more BAT entries than the size needs; locator `Platform Data Space` in bytes rather than sectors.
- In scope: blktap's batmap (user, 2026-12-31); split disks (`.vhd`, `.v01`, ...; at most 64 pieces), written and read by Virtual PC 2004 SP1 in the Windows 2000 machine (user, 2026-12-31).
- Out of scope: blktap keyhash (encrypted) and every full-disk encryption, blktap version 0.1, a child of a raw parent, the local-time timestamp (user, 2026-12-31); VHD Set and change-tracking files, other formats (one candidate row each) (user, 2026-12-31); VirtualBox as a writer or a run reader, its source a pointer only (user, 2026-12-31).

## 2. Writers and readers
- Reference writer: Hyper-V / virtdisk on Windows Server 2025 (`New-VHD`, `Convert-VHD`, `Resize-VHD`, `Optimize-VHD`, `Merge-VHD`, `Set-VHD`). Common writers: `qemu-img`
  (subformat `dynamic`, `fixed`), `vhd-util` (blktap), `VBoxManage`, Disk2vhd. Foreign creators by creator string: `vpc ` (Virtual PC), `vs  ` (Virtual Server), `win `, `qemu`,
  `tap`, `vbox`, `d2v`, `wa` (Azure), `CTXS` (XenConverter).
- Older writer and reader of split disks: Virtual PC 2004 SP1 on the Windows 2000 machine under QEMU. It splits a
  dynamic disk that grows past 2 or 4 GiB; the disks here are small ones that it wrote as one file, that we cut into pieces in the same way and that it then read.
- Debugging tools (never writers): `vhd-util read`, `vhdiinfo`, 7-Zip listing.
- Reference reader: Windows (vhdmp). Working system not ours for valid images: Windows Server 2025 VM `corpus-server2025` by job. Outside readers for broken images: libvhdi and
  7-Zip (pure readers, different origin); `vhd-util check` is the checker; qemu reads only fixed and dynamic, never a parent.
- Systems that differ from the reference reader: all open readers depart from the specification in footer choice and checksum use (`traces/`).

## 3. Checker, log and reading
- Checker: `vhd-util check -n <file>` (blktap v4.0.8). It reports and never repairs; repair is only `vhd-util repair` (footer from its copy) and VirtualBox's repair. Its exit code
  on a sound file is meant to be 0, but it also gives 22 for sound disks made by Windows: it takes their geometry for too large and finds fault with the parent's name. So its complaint
  alone says nothing against a valid disk; what it said of each is in `readers.tsv`.

| Verdict | `vhd-util check -n` result | Windows `Test-VHD` |
|---|---|---|
| clean | exit 0 | True |
| repaired | not available (the checker does not repair) | not available |
| problem left | a positive errno, first fault of the first failing stage | False |
| stopped | the same codes; not distinct | False |

- No log or journal. A state byte (Saved State, footer offset 84) exists; what Windows does with it was not tried.
- Opening and reading: open the file (and its chain) and read sector ranges of the virtual disk; no file system.
- Where the specification and the readers differ (`readers.tsv`, `traces/`), the order of truth decides.

## 4. Keys and build host
- Option keys (`keys.tsv`): `qemu-img:<option>`, `vhd-util:<command>:<option>`, `VBoxManage:<option>`, `New-VHD:<parameter>` and the other cmdlets, `virtdisk:<field>`.
- Settings that look like actions: `Set-VHD -ParentPath` re-points a parent; `Convert-VHD` makes a new file. Actions that look like settings: none known.
- Standard build host: Windows Server 2025 with Hyper-V for the reference writer; WSL Ubuntu 24.04 for open writers at their pinned releases (`sources.json` `environment`).
- Closed writer: the structures of a disk that Windows made are found in the finished file; the exact edits are in each record's `build`.

## 5. Field edits
- References (closed list, `locators.tsv`): footer at end of file; footer copy at 0; dynamic header at footer `Data Offset`; BAT at header `Table Offset`; block n at BAT[n] x 512;
  locator data at entry `Platform Data Offset`; parent file by locator and `Parent Unique ID`.
- Values: big-endian integers; byte strings in hex; UTF-16BE parent name; W2ru/W2ku locator data UTF-16LE. Derived values an edit makes stale are named in the record: footer
  checksum and its copy, dynamic header checksum, CHS from size, `Max Table Entries`, child's parent UUID and time stamp.
- Structures stored compressed: none.

## 6. Objects and granularity
- Objects of the variation table: the disk (footer, size, geometry), the dynamic header, the BAT, a block (bitmap and data), a parent chain (identity and locators).
- What one case is: one mistake of a reader that one form on the disk shows.

## 7. Format-specific rulings
- A form that the text forbids, that no writer or cause leaves, and that the open readers accept: a VAL case (leniency) only if Windows accepts it and a writer or a hand-made file holds it; if Windows refuses, out or a guard by its limit. Windows Server 2025 was asked for each such form, and its answer is in the case's notes or in `candidates.tsv` (user, 2026-12-31).
- In doubt no case; components are tested, not combinations (rule book A3).
- MS-VHDX revisions before 8.0 are not used (user, 2026-12-31).
- qemu-img v11.2.0 is built from the full release tarball with Ubuntu's packages in WSL (user, 2026-12-31).

- **The files are the thing under test.** The store keeps them as they are (`container` none), and `place` is the name that each needs when the fixture is opened. Roles: `image` (the
  one to open), `parent`, `extent` (a later piece of a split disk), `decoy` (a file that a wrong reader takes for the parent).
- **The listing** is what was written (`designs.py`), never what a reader gave: a line for each MiB of content, one for a stretch of zeros (`zeros`) or of lost bytes (`errors`). Bytes
  without a line have no right value. Windows Server 2025 (Virtual PC 2004 SP1 for a split disk) read every range; of zeros over 256 MiB it read the two ends.
- **Two right answers.** A disk that Windows reads and that a reader may refuse, such as one whose log waits (user, 2026-12-31), has `may_refuse` in the manifest, with the reason. A form that Windows reads and the text does not allow has one answer: it reads, and its basis is `agreed`. A disk that Windows refuses and that
  a reader may open (a lost part, a wrong checksum over sound fields) has `refuses` with an empty `lenient`: refused, or exactly the listing. `linux: ok` beside it only says that there is a listing.
- **Where Windows refuses the whole disk for one lost or senseless block**, that is the strict answer; the record's `expected` says what a reader gives that opens it.

## 8. Scoped view keys
None: the listing has only the common keys.
