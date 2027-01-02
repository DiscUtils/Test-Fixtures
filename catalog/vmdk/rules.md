# Rules for `vmdk` records

**Version:** 1, frozen 2027-01-02. **Record format:** version 6. **Changes:** none yet.

A rule marked (user, date) is not reopened by a worker or reviewer. What has no such mark comes from the sources (`sources.json`).

## 0. Run facts
- Sources: as in `sources.json`: `vmdk-spec` 5.0 (VMware, EN-000777-00, 2011-12-20, read on the web only, cited by heading), qemu v11.2.0, libvmdk 20260714, open-vmdk v0.3.13,
  VirtualBox 7.2.24, 7-Zip 26.07. Authority: `vmdk-spec`, class `specification`; where it is silent, VMware's own programs would have the last word, and none was available.
- Cut-off: qemu release_0_6_1 (first VMDK code); older VMware forms (hosted COWD) are candidates.
- Variants: the createType of the descriptor and the extent types; a record says which by `requires` (`vmdk:createType=<value>`, `vmdk:extent=<type>`).
- Areas: `areas.tsv`. Owners of shared topics: the embedded descriptor's position and size fields are HEADER, its text DESCRIPTOR; an extent's size against the sparse header's
  capacity is EXTENT; the footer header copy of a stream is STREAM; GTE values 0 and 1 are GRAIN, also in a stream; CID and parentCID are CHAIN, other header keys DESCRIPTOR.

## 1. Scope
- **Without VMware** (user, 2027-01-02): no VMware program could be had, so the set stands without one. A case is in the set when its answer follows from what was written or from the
  specification, and, for a valid form, when an outside program that did not write the disk gives the expected data; a form that no writer at hand makes needs two. It waits as a candidate ("waits for VMware") when the outside
  programs disagree and the text does not settle it, when the answer is a guess of what VMware does, or when only the writer confirms it. A refusal or an error has its basis in the text or in
  a second outside program.
- Two exceptions. VMDK-VAL-CHAIN-007 (user, 2027-01-02), a parent named by a full path: only its writer, QEMU, confirms it; the text calls the hint the path to the parent and does not limit it.
  VMDK-GRD-CHAIN-010, two links that name each other: no program at hand gives the refusal; it follows from the text's chain, which ends in a link without a parent.
- Forms that only ESXi makes are out (user, 2027-01-02): COWD, seSparse, thin and raw mappings.
- A program that refuses the sound disk of a kind too is no witness for a broken one: 7-Zip reads no child disk and no stream without a marker before its tables, vmdkmount no
  `monolithicFlat` disk. `readers.tsv` says so in the row.
- Leniencies of the open readers: hosted sparse version 3; zlib streams where the text names RFC 1951; keys in any case; a bare (unquoted) createType; CRLF line ends; grain sizes that
  are not a power of 2 (qemu).
- Out of scope: encryption; VMFS the file system; OVF and OVA packaging beyond the VMDK it carries; VirtualBox as a writer or a run reader, its source a pointer only.

## 2. Writers and readers
- Reference writer and reader: VMware's programs, closed and not available. What only they can answer is in `.corpus-work/vmdk/vmware-jobs.md` (working files, not published), with the command for each question.
- Writers of this set: qemu-img 11.2.0 (subformats monolithicSparse, monolithicFlat, twoGbMaxExtentSparse, twoGbMaxExtentFlat, streamOptimized; zeroed_grain; backing file) and
  vmdk-convert of open-vmdk 0.3.13 (streamOptimized).
- Debugging tools (never writers): `vmdkinfo`, `vmdk-convert -i`, `qemu-img info`, 7-Zip listing.
- Outside readers, each of another origin: qemu (qemu-img convert, qemu-io), libvmdk (vmdkmount), 7-Zip.
- Systems that differ from the reference reader: every open reader in descriptor parsing and limits (`traces/`).

## 3. Checker, log and reading
- Checker: `qemu-img check -f vmdk` (walks the primary GD/GT; no repair: `-r` gives exit 63). Its exit code on a sound file is 0. VMware's
  `vmware-vdiskmanager -e` (check) and `-R` (repair) are unobserved.

| Verdict | `qemu-img check -f vmdk` | `vmware-vdiskmanager -e` |
|---|---|---|
| clean | exit 0 | unobserved |
| repaired | not available (no repair) | unobserved (`-R`) |
| problem left | exit 1 (an error returned; corruption is not told apart) | unobserved |
| stopped | exit 1 | unobserved |

- No log in hosted sparse, flat or stream extents. uncleanShutdown (byte at 72 of the KDMV header; u32 of the COWD header) is a state, not a log. seSparse has a journal
  (qemu refuses a pending replay); it is out of the set.
- Opening and reading: open the descriptor (or the sparse file with an embedded one) and read sector ranges of the virtual disk; no file system.

## 4. Keys and build host
- Option keys (`keys.tsv`): `qemu-img:<option>` (subformat, zeroed_grain, adapter_type, hwversion, toolsversion, compat6, backing_file), `vmdk-convert:<flag>`,
  `VBoxManage:<variant>`, `vmware-vdiskmanager:<flag>`, `vmkfstools:<flag>`, `descriptor:<key>` for edits of the text.
- Settings that look like actions: none known. Actions that look like settings: `zeroed_grain` only matters with a zero write (qemu-io).
- Standard build host: WSL Ubuntu 24.04 with the pinned open writers.

## 5. Field edits
- References (closed list, to `locators.tsv`): descriptor text at header descriptorOffset (embedded) or the descriptor file; extent n's file by its extent line; KDMV header at 0
  of a sparse extent; footer header at end minus 1024 (stream, gdOffset = GD_AT_END); GD at gdOffset, RGD at rgdOffset; GT n at GD[n]; grain by GTE x 512; marker at a grain's
  sector; COWD header at 0, its GD at gdOffset; parent by parentFileNameHint.
- Values: little-endian integers, packed; descriptor text as ASCII/UTF-8 lines. No checksums. Derived values an edit leaves stale: RGD/RGT against GD/GT; footer against first
  header; descriptorSize against text; overHead and gdOffset; child's parentCID against the parent's CID; extent sector counts against capacity; COWD freeSector and numGDEntries.
- Structures stored compressed: grains of a stream-optimized extent (deflate, zlib-wrapped in every writer read); stored uncompressed by subformat monolithicSparse.

## 6. Objects and granularity
- Objects of the variation table: the descriptor, an extent line and its file, a sparse extent header, the grain directory and tables, a stream (markers and footer), a parent chain.

## 7. Format-specific rulings
- In doubt no case; components are tested, not combinations (rule book A3). A form that the text forbids or does not name, that no writer leaves and that the open readers accept, is a
  candidate until VMware is seen to accept it.
- **The files are the thing under test.** The store keeps them as they are (`container` none), and `place` is the name that each needs when the fixture is opened. Roles: `image` (the one to
  open), `descriptor`, `extent`, `parent`, `decoy` (a file that a wrong reader takes for the parent or the extent).
- **The listing** is what was written (`designs.py` of corpus-vmdk), never what a reader gave: a line for each stretch of content, of zeros (`zeros`) or of lost bytes (`errors`).
- **Two right answers.** A disk that a right reader may refuse whole or read with an error for the lost range has `refuses` with an empty `lenient`: refused, or exactly the listing.
- **Sector size.** The text counts in sectors of 512 bytes. Where a descriptor names another sector size the listing gives none, since no program at hand shows it.

## 8. Scoped view keys
None: the listing has only the common keys.
