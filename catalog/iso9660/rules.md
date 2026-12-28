# Rules for `iso9660` records

**Version:** 1, frozen 2026-12-27 on the user's answers (SI-132). **Record format:** version 5. **Changes:** 2026-12-28, the user's answers before the audit
(section 1: path tables, zisofs, El Torito, past forms).

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `iso9660`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources: `ecma-119` 6th edition (and the five earlier ones), `linux` v7.3 (`fs/isofs/`), `libisofs` and `libisoburn` 1.5.8.pl02,
  `cdrkit` 1.1.11, the current `mkisofs` (see sources.json), `libarchive` v3.8.12, `src` (NetBSD makefs and kernel reader), under
  `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. Authority: `ecma-119`, class `specification`. Joliet is its Annex C.
- The extensions have their own authorities, class `specification`: `susp` draft 1.12, `rrip` draft 1.12 and `el-torito` 1.0. They are in the local cache only: read them, point to them by section, never commit
  or quote them at length (user, 2026-12-27). RRIP 1.09 and 1.10 are not available: what differs there (PX of 36 bytes, the RR entry, `RRIP_1991A`) rests on the programs.
- Cut-off (user, 2026-12-27): ECMA-119 2nd edition (1987), Rock Ridge 1.09; `linux` v2.6.12, the oldest release in the history of each other tree, `cdrkit` 1.1.11.
- Areas, their features and the owner of each cross-area topic:
  - `volume`: `ISO9660-VD` (the descriptor sequence, its terminator, the primary descriptor's fields, versions), `ISO9660-BLOCK`
    (logical block and sector sizes), `ISO9660-PATHTABLE` (path tables, both byte orders, optional copies), `ISO9660-ENHANCED`
    (the enhanced descriptor of ISO 9660:1999).
  - `directory`: `ISO9660-DIR` (directory records and extents: `.` and `..`, padding, sector ends, order, depth), `ISO9660-NAME`
    (identifiers: levels, extension, version number, characters, separators, relaxed names), `ISO9660-FLAGS` (hidden, associated,
    record, protection), `ISO9660-TIME` (the 7-byte time and its zone).
  - `file`: `ISO9660-FILE` (extents of a file: empty, one, several sections, sizes at 2 and 4 GiB), `ISO9660-INTERLEAVE` (file units and
    gaps), `ISO9660-XAR` (extended attribute records).
  - `rockridge`: `ISO9660-SUSP` (the system use area: SP and its skip, CE continuation areas, ST, PD, ER, ES, unknown entries),
    `ISO9660-RRNAME` (NM), `ISO9660-RRATTR` (PX, PN, TF, SF), `ISO9660-RRLINK` (SL), `ISO9660-RRRELOC` (CL, PL, RE).
  - `joliet`: `ISO9660-JOLIET` (escape sequences and UCS-2 levels, its descriptor), `ISO9660-JNAME` (names in UCS-2 or UTF-16).
  - `tree`: `ISO9660-TREE` (which name tree a right reader shows when a disc has several).
  - `session`: `ISO9660-SESSION` (a later session's descriptors, extents in earlier sessions, a replaced or removed file).
  - `zisofs`: `ISO9660-ZISOFS` (compressed file contents and their ZF entry), about 6 cases.
  - `eltorito`: `ISO9660-ELTORITO` (boot record descriptor, boot catalog, entries, sections, emulation kinds).
  - Invariant areas: `ISO9660-INV-<feature without ISO9660->`.
  - Cross-area: a field recorded in both byte orders is owned by the structure that holds it. The Joliet tree's directory records are
    `directory`'s; only what differs there is `joliet`'s. Rock Ridge's effect on a multi-section file is `file`'s.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched.

## 1. Scope

The default scope is conventions section 7.
What is valid (record-format section 8): the specification decides: `ecma-119` with `susp`, `rrip` and `el-torito` (user, 2026-12-27).

Format-specific exceptions:

- In: the base format, Joliet, Rock Ridge (SUSP/RRIP), multi-session, El Torito boot records, files in several extents (user, 2026-12-27).
- Out: the UDF half of a bridge disc, audio tracks, Apple HFS hybrids (user, 2026-12-27).
- Components are tested, not combinations: a name form is not repeated for every tree, nor a tree for every session (user, 2026-12-27).
- A form with no nameable reader's mistake is no record (user, 2026-12-27).
- In: zisofs (about 6 cases, area `zisofs`); one disc that carries a USB partition table in its system area, read from its start (area `volume`) (user, 2026-12-27).
- Out: High Sierra discs, Acorn names, raw 2352-byte sector images, volume sets of several discs (user, 2026-12-27).
- AAIP (AL), Apple (AA, BA) and CD-ROM XA entries only as something a reader steps over; their content is not compared (user, 2026-12-27).
- Path tables: only where a fault changes the listing (user, 2026-12-27).
- The five cases of valid path tables (ISO9660-PATHTABLE-001, ISO9660-PATHTABLE-002, ISO9660-PATHTABLE-003, ISO9660-PATHTABLE-004, ISO9660-PATHTABLE-005) stay: a reader that finds directories by the path table can get them wrong (user, 2026-12-28).
- All nine zisofs cases stay (user, 2026-12-28).
- ISO9660-PATHTABLE-006, ISO9660-ZISOFS-010 and ISO9660-ZISOFS-011 stay (user, 2026-12-28).
- The public zisofs2-tools source is read for the framing of version 2 blocks, never run or committed; an algorithm whose layout stays unclear is left out of ISO9660-ZISOFS-010 (user, 2026-12-28).
- The 32 El Torito cases stay as the scope; the audit looks for overlap among them (user, 2026-12-28).
- A form that only an old release of a writer wrote is a case (user, 2026-12-28).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/iso9660/sources.json`.

- Reference reader: `linux` (fs/isofs). It writes nothing.
- The writers and their roles: sources.json. `xorriso` is the first choice for a build, then the current `mkisofs`, then others.
- Debugging tools (never writers): `isoinfo`, `isodump`, `isovfy`, `iso-info`, `xorriso`'s report commands; field edits by `poke.py`.

## 3. Checker and verdict mapping

- Checker: none: `expected.checker` is left out.
- The log: none.
- The reader's open step and read: `mount -t iso9660 -o ro` of a loop device, directory walks and file reads. Options that change how
  a form is read (`norock`, `nojoliet`, `map=`, `check=`, `hide`, `showassoc`, `cruft`, `block=`, `session=`, `sbsector=`) go in `reader_parameters`.
- The defining document decides: ECMA-119 (its Annex C for Joliet), SUSP, RRIP, El Torito (user, 2026-12-27). `expected` holds the right answer by what the writer was given, then that document, then programs with no
  common code. Where Linux does otherwise, `notes` say so after "Linux differs:", with its access word and what it shows; Phase 2 corrects the listing.
- What the document allows is valid, also when no writer makes it or Linux refuses it: a case, built by a field edit, status `reader-only` (user, 2026-12-27).
- What the document forbids is a fault. If a writer makes the form it is a case with the exact values as the answer; if none does it is an invariant: a strict reader reports it, a lenient one reads on with the
  exact values (user, 2026-12-27).
- A rule or answer that rests only on Linux's habit is dropped, unless a document or two unrelated programs agree (user, 2026-12-27). A loop, an overread or a hang is always a rule.
- Where a document leaves a value open (PN, how major and minor are packed), the answer is what the writer was given.

## 4. Key mapping and build host

- Option keys: `<tool>:<option>`, rows of `catalog/iso9660/keys.tsv`. Mount options: `{"mount": "<option>"}`.
- Standard build host: the shared Linux v7.3 build VM and WSL Ubuntu 24.04. The pinned `xorriso` and `mkisofs` are built under `/opt/corpus` (paths in `run-lines.py` and run-facts); Ubuntu's own `xorriso` 1.5.6 lacks options
  and its `mkisofs` is genisoimage. `genisoimage`, `bsdtar` and `makefs` are the Ubuntu packages. Every `build` line runs with `.claude/skills/corpus-iso9660/scripts/run-lines.py`.

## 5. Reference kinds

A field edit names its structure by a row of `catalog/iso9660/locators.tsv` and one of:

- `the volume descriptor n` (sector 16 + n), or `the primary | first supplementary | enhanced | boot record descriptor`
- `the path table (little-endian | big-endian | optional) of descriptor d`, and `the path table record n` of it
- `the directory record of path P in tree T`, and `the section n of path P` for a file with several records
- `the system use entry S (occurrence n) of path P`, in the record or in a continuation area
- `the continuation area n of path P`
- `the extent of path P`
- `the system area` (sectors 0 to 15), as free space for a block an edit adds
- `the boot catalog`, and `the boot catalog entry n`

Edit values: `le16`, `le32`, `be16`, `be32`, `both16`, `both32` (both byte orders, as ECMA-119 8.2.3 and 8.3.3 store them), hex byte strings, text with its
character set. Offsets are 0-based from the start of the named structure. No structure of the format has a checksum except the El Torito validation entry: `checksum` is `none` elsewhere.
No metadata is stored compressed; file contents are only under zisofs.

## 6. Objects and granularity

- Objects: volume descriptor sequence; path table; directory (its extent and records); name; file (its sections, extended attribute
  record, interleaving); times; system use area (SUSP); Rock Ridge name; Rock Ridge attributes; symbolic link; relocated directory;
  Joliet tree; tree choice; session; boot catalog.
- Granularity: one case per on-disk form that changes how a reader interprets the structure, each naming the mistake it catches. Plain
  data has one representative and its edges. A form that many writers make is one case.

## 7. Format-specific rulings

- One listing for each disc: Rock Ridge when the root carries its marks (SP and ER), else Joliet, else enhanced, else plain (user, 2026-12-27). A case on a disc with more than one tree says so with `reader_parameters` `{"tree": "plain | rock-ridge | joliet | enhanced"}`; without it the case holds in the tree
  of that listing.
- Names of the plain tree: the recorded characters in their recorded case, without a final `;1` and then without a final dot; any other version stays (`README.TXT;2`) (user, 2026-12-27). Linux lowers A to Z.
  An enhanced tree has no version numbers or separators (ecma-119 8.5.1), so its names are shown exactly as recorded.
- Owner and mode are compared only with Rock Ridge (user, 2026-12-27).
- The listing is always that of the last session (user, 2026-12-27).
- A date recorded as all zero is "not specified" (ecma-119 10.1.6), not a fault and not a date. In a Rock Ridge tree the listing may then show no date or the directory record's: not compared.
- A record without NM in a Rock Ridge tree is listed under its identifier (rrip 4.1.4) as the plain tree shows it, so without `;1`.
- A volume number, a set size or an identifier no reader uses to find or show data is plain data: one representative.
- A field stored in both byte orders whose halves disagree is one invariant for each structure, not one for each field. The lenient answer takes the little-endian half: Linux, libarchive and every other reader read here take it.
- The dates of an extended attribute record (ecma-119 10.5.6) and the date of its directory record (10.1.6) are both on the disc, and the standard does not say which of them a listing shows; NetBSD takes the first only when asked. The date of such a file is not compared.
- The plain, Joliet and enhanced trees store one date, which is `mtime`; `atime`, `ctime`, owner, mode and links are compared only in a Rock Ridge tree, and there only where an entry gives them.

## 8. Scoped view keys

Generated by `make-designs.py registry` from `REGISTRY` in `.claude/skills/corpus-iso9660/scripts/phase2.py`; do not edit by hand.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `iso9660:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own | named | list of STATX_ATTR_* names, lowercase | reader |
| `iso9660:blocks` | Entry: statx stx_blocks (inode.c isofs_read_inode: the size in units of 512 bytes) | number | 512-byte units | reader |
| `iso9660:blksize` | Entry: statx stx_blksize | number | bytes | reader |
| `iso9660:rdev` | Entry: statx rdev major and minor, for a device node, null otherwise; pairs with the fact iso9660:entry.device | number | [major, minor] | reader |
| `iso9660:statfs_bsize` | Volume: statfs f_bsize; pairs with the fact iso9660:pvd.block | number | bytes | reader |
| `iso9660:statfs_frsize` | Volume: statfs f_frsize | number | bytes | reader |
| `iso9660:statfs_blocks` | Volume: statfs f_blocks (the volume space size); pairs with the fact iso9660:pvd.blocks | number | blocks | reader |
| `iso9660:statfs_bfree` | Volume: statfs f_bfree (always 0) | number | blocks | reader |
| `iso9660:statfs_bavail` | Volume: statfs f_bavail (always 0) | number | blocks | reader |
| `iso9660:statfs_files` | Volume: statfs f_files | number | count | reader |
| `iso9660:statfs_ffree` | Volume: statfs f_ffree (always 0) | number | count | reader |
| `iso9660:statfs_namemax` | Volume: statfs f_namemax | number | bytes | reader |
| `iso9660:statfs_flags` | Volume: statfs f_flag of the view mount | named | list of ST_* names, lowercase | reader |
| `iso9660:tree` | Volume: the tree that the driver lists, told by the options it shows and the trees of the disc; pairs with the fact iso9660:tree.shown | named | plain, rock-ridge, joliet | reader |
| `iso9660:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (inode.c isofs_show_options) | named | list of option words as the driver prints them | reader |
