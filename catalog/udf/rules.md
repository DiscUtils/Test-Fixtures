# Rules for `udf` records

**Version:** 1.3, frozen (2026-12-19). **Record format:** version 6. **Changes:**
- 1 (2026-12-19): pilot findings (partition, file) written into sections 4, 5 and 7; no user decision changed. Migration: fix units
  `migrate-v1-partition` and `migrate-v1-file` over the pilot's records.
- 1.1 (2026-12-19): offsets are integers (record-format lint); variable parts get unsized locators. Migration: none (the lint
  already refused expression offsets).
- 1.2 (2026-12-22): `requires` holds needs, not choices; the rule on untraced defaults, which put choices there, is withdrawn
  (the writers are traced and the build check ran them). Migration: fix units `audit-fix-cases/req-*`.
- 1.3 (2026-12-30): follows record format 6; the cases were reduced and renamed by the rule book (SI-144, `names.tsv`). No ruling changed.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `udf`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler. A rule marked (orchestrator, unattended, date) is the inclusive option taken in an unattended run and
is listed for the user under "Open decisions" in the run's PROGRESS.md; the user may reverse it.

## 0. Run facts

- Sources: `linux` v7.3 (`fs/udf/`), `udftools` 2.3, `src` (NetBSD, netbsd-10 branch commit 867ccd5d), `cdrkit` 1.1.11,
  `ecma-167` (3rd edition 1997; 2nd edition 1994), `osta-udf` (1.02, 1.50, 2.00, 2.01, 2.50, 2.60), under
  `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. Authority: the order of truth (next item): the build's commands, then ECMA-167 and the OSTA UDF specifications, then several programs that agree; `linux` (sources.json `authority`, class `reference-implementation`) is the reference reader, not the authority (NOTE-12 ruling 1). Pointers into NetBSD use the source name `src`, not `netbsd` (the writer's name).
- Format documents: ECMA-167 and the OSTA UDF specifications. `expected` follows the order of truth (conventions, "The order of truth",
  agreed with the user 2026-12-24): what the build wrote, then these documents, then several programs that agree. Where Linux or another
  system answers otherwise, its word stays in readers.tsv and the difference goes in `notes`; where Linux reads on with exact values, that is
  the record's lenient answer (NOTE-12 ruling 1, 2026-12-31; this replaces the wording of 2026-12-19, "`expected` follows Linux").
- Cut-off: Linux v2.6.12 (fs/udf is present from the first tag of the git history); udftools 1.0.0b1. Revisions: UDF 1.02 (the
  first OSTA revision a reader meets) to 2.60 (user, 2026-12-19). UDF 1.00 and 1.01 are out (no writer in the sources writes them
  except `mkudffs --udfrev 1.01`, which is in as a value of that option).
- Areas, their features and the owner of each cross-area topic:
  - `volume`: `UDF-VRS` (volume recognition sequence, the ISO 9660 coexistence), `UDF-ANCHOR` (anchor volume descriptor pointers
    and their placement), `UDF-VDS` (PVD, IUVD, PD, LVD, USD, TD, VDP, main and reserve sequences), `UDF-LVID` (logical volume
    integrity, its implementation use, open and close state), `UDF-REV` (revision identifiers and their placement), `UDF-BLOCK`
    (block size, session start and last block). Owns everything up to the partition maps.
  - `partition`: `UDF-PMAP` (partition maps: type 1, type 2), `UDF-SPARING` (sparable partitions and sparing tables), `UDF-VAT`
    (virtual partitions, VAT 1.50 and 2.00), `UDF-META` (metadata partition: main, mirror and bitmap files). Owns the mapping of a
    logical block to a sector.
  - `file`: `UDF-FSD` (file set descriptor, root and stream directory ICBs), `UDF-ICB` (ICB tag, strategies 4 and 4096, indirect
    entries, terminal entries), `UDF-FE` (file entry), `UDF-EFE` (extended file entry), `UDF-AD` (short, long, extended and in-ICB
    allocation, extent types, allocation extent descriptors), `UDF-FTYPE` (file types), `UDF-TIME` (timestamps), `UDF-PERM`
    (permissions, uid, gid, flags). Owns everything inside an ICB except EAs.
  - `directory`: `UDF-FID` (file identifier descriptors, parent entry, characteristics, implementation use, padding),
    `UDF-NAME` (d-strings, OSTA compressed unicode 8 and 16, name lengths and character sets), `UDF-SYMLINK` (path components).
  - `ea`: `UDF-EA` (extended attribute header and space, ECMA-167 and UDF implementation and application use EAs), `UDF-STREAM`
    (named streams and the stream directory).
  - `space`: `UDF-SPACE` (space bitmaps, unallocated space tables, freed space, partition integrity), `UDF-UNIQUE` (unique IDs).
  - Invariant areas: `UDF-INV-VOLUME`, `UDF-INV-PARTITION`, `UDF-INV-FILE`, `UDF-INV-DIR`, `UDF-INV-EA`, `UDF-INV-SPACE`.
  - Cross-area: descriptor tags (checksum, CRC, location) are `volume`'s; the area of the structure carrying a tag owns its cases.
    Revision-dependent forms belong to the area of the structure, with the revision in `requires`.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched (corpus-audit).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific exceptions:

- In: all UDF revisions 1.02 to 2.60, with what each adds: sparable partitions and sparing tables, virtual partitions and the VAT
  for write-once media, metadata partitions (user, 2026-12-19).
- A form no Linux tool writes is a case built by field edit (user, 2026-12-19). Forms only Windows or macOS write are such cases,
  from the specification and their documentation, `confidence` as the evidence allows.
- An ISO 9660 bridge's own structures belong to an ISO 9660 catalog; only their coexistence with UDF (CD001 descriptors in the
  volume recognition sequence, shared sectors) is in (task brief, 2026-12-19).
- Named streams and the stream directory are in as cases, though Linux exposes no stream (orchestrator, unattended, 2026-12-19).
- The Linux driver writes no VAT and no metadata-partition volume (it mounts them read-only): their forms are built by mkudffs where
  it writes them, else by NetBSD (`newfs_udf`, `makefs`) or field edit.

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/udf/sources.json`.

- Reference writers: `linux` (fs/udf), `mkudffs`, `udflabel`, `wrudf`, `cdrwtool` (udftools).
- Common writers: `netbsd` (kernel udf), `newfs_udf`, `makefs udf`, `genisoimage` (UDF 1.02 bridge), `windows`, `macos`
  (observed, closed; documentation only in Phase 1) (orchestrator, unattended, 2026-12-19: NetBSD and cdrkit added as open
  writers of forms the Linux tools do not write).
- Reference reader: `linux` (fs/udf).
- Debugging tools of this format (never writers; build methods): `udfinfo` (dump), field edits by the corpus's own `poke.py`.

## 3. Checker and verdict mapping

Record-format sections 7 and 10.

- Checker: udftools 2.3 has no released fsck. `udfinfo` is the checker of record (user: udftools are the reference checker,
  2026-12-19): it reads the volume and warns where descriptors disagree or are invalid; it repairs nothing. Run Phase 2 observes:
  `udfinfo <image>`. NetBSD `fsck_udf` is another system's checker: its behaviour goes in `notes` only.

| Verdict | `udfinfo` result |
|---|---|
| clean | exit 0, no warning on stderr |
| fixed | never (udfinfo writes nothing) |
| problem left | exit 0 with a warning, or a non-zero exit after reading the volume |
| aborted | non-zero exit before the volume is read (no anchor, no VRS, unreadable VDS) |

- Edges: `udfinfo` falls back to the anchor at 512 with a warning: that is `problem left`, not `aborted`.
- The log: UDF has no journal. The LVID's integrity type (open or close) is the volume's dirty state: Linux marks it open on a
  read-write mount and closes it at unmount; a reader that finds it open has no log to replay.
- The reader's open step and read: `mount -t udf -o ro` of a loop device (the image), then directory walks and file reads; mount
  options that change how existing forms are read: `novrs`, `bs=`, `session=`, `lastblock=`, `anchor=`, `unhide`, `undelete`,
  `utf8` / `iocharset=`, `uid=` / `gid=` / `umask=` / `mode=` / `dmode=` (and their `forget`/`ignore` forms). A read-write mount
  is a second open step, observed where the record says so (Linux refuses rw or downgrades to ro by revision, access type and
  partition kind).
- Authority and reference reader: no disagreement to rule on: the authority is the reference reader; where ECMA-167 or OSTA UDF
  say otherwise, `notes` (user, 2026-12-19).

## 4. Key mapping and build host

Record-format sections 4 and 6.

- Option keys: `<tool>:<option>` for `mkudffs`, `udflabel`, `wrudf`, `cdrwtool`, `newfs_udf`, `makefs`, `genisoimage`, rows of
  `catalog/udf/keys.tsv` (made from the recipe lists). `mount:<option>` for Linux mount options.
- Environment keys: `<tool>:env` where a tool reads a variable (none known); configuration keys: none.
- Settings that look like actions: `mkudffs:--media-type` fixes access type, partition kind and strategy (it must precede
  `--udfrev`); `mkudffs:--closed` closes write-once media (a setting of the image, not an operation). Actions that look like
  settings: `udflabel` options rewrite descriptors of an existing image (a build step on the host).
- Standard build host: WSL Ubuntu 24.04 with udftools 2.3 and the Linux v7.3 build VM of the ext4 corpus (orchestrator,
  unattended, 2026-12-19; named in `sources.json` `environment` at Phase 2). One-time setup: none beyond the ext4 build VM.
- Values in `requires`: an option that takes a value has it (`mkudffs:--udfrev=0x0250`); a flag option has `true`; a
  mount option without a value has `true`. `reader_parameters` is an object of mount option keys to values (record-format
  question, orchestrator, unattended, 2026-12-19).
- Bases: a field edit names as base the case that builds the nearest valid form (a case ID), or `fresh image` with the
  `mkudffs` options as choices in `build.how`, those the form needs also in `requires`. Linux writes regular files only through a read-write mount of the image: a base that needs a
  user file is the case that writes it, or `fresh image` plus a build step that mounts rw, writes the file and unmounts.
- `requires` holds only settings without which the form cannot arise (record-format section 6). The revision, block size, media
  type, allocation form or mount option that a route merely uses is a labelled choice in `build.how` ("choice: `--udfrev=0x0150`"),
  and values that cannot give the form go in `excludes`. A form that several values give and no other does lists those that fail in `excludes`.
- Closed-writer base dumps: none (Windows and macOS are documentation only in Phase 1).

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use to locate a structure:

- `the sector N of the volume` (fixed: VRS descriptors from byte 32768, anchors at 256, N-256, N-1, 512)
- `the descriptor with tag identifier T at position i of the main (or reserve) volume descriptor sequence`
- `the logical volume integrity descriptor` (the first extent of the LVD's integrity sequence; the last LVID of the sequence)
- `the file set descriptor` (the LVD's logical volume contents use)
- `the sparing table i` (the sparable partition map's locations)
- `the VAT file entry` (the last recorded block of a virtual partition)
- `the metadata file, metadata mirror file or metadata bitmap file entry` (the metadata partition map's locations)
- `the file entry of path P` (the ICB the FID of P points to; the root from the FSD; a stream directory from the FE's stream ICB)
- `the FID of name N in directory P`
- `the n-th allocation descriptor of path P` and `the allocation extent descriptor n of path P`
- `the space bitmap descriptor (or unallocated space entry) of partition p`

Locators: `catalog/udf/locators.tsv`. Edit values: little-endian integers (`le16`, `le32`, `le64`), byte strings in hex, d-strings
as text with their encoding byte and length byte stated. Every edit of a tagged descriptor says whether the tag checksum and the
descriptor CRC are recomputed (`checksum` of the route), and an edit of a field the LVID or a VAT counts says whether the count is
kept. Expressions of named fields of the base: allowed (`lengthOfImpUse + 1`), bitwise ones included (`flags | 0x0003`,
`flags & ~0x0007`).

Added at version 1 (orchestrator, unattended, 2026-12-19, from the pilot):

- More reference kinds: `the volume structure descriptor with identifier I at sector N` (BEA01, NSR02, NSR03, TEA01, CD001);
  `the partition map n of the logical volume descriptor` (counted from 0 in the LVD's map table); `the VAT entry of virtual
  block B` and `the VAT header`; `the sparing entry n of sparing table i`; `a free block of partition p chosen by the
  builder` (the record states what must not be there: the builder picks any block the space bitmap marks free, and the case
  names it once in `how` so later edits refer to it).
- Offsets are counted from the start of the descriptor (its tag at byte 0), never from an embedded structure: the ICB tag of a
  file entry is bytes 16 to 35 of the FE or EFE. Where a field's offset differs between FE (tag 261) and EFE (tag 266), the edit
  names the descriptor (`the file entry of path P (EFE)`) and gives the EFE offset; a record valid for both gives both.
- A field beyond a locator's fixed part (the file identifier, extended attributes, allocation descriptors, VAT entries, sparing
  entries) is edited through the unsized locator of that part (`fileIdent`, `extended attributes`, `allocation descriptors`,
  `VAT entries`, `sparing entries` in locators.tsv), with an integer offset counted from the start of that part (v1.1).
- A repeated edit (a chain of k indirect entries, k copies) is one edit in `how` stated as `repeat k times: ...`; a copy of a
  block is `copy block X to block Y` in `how`, then edits on the copy (orchestrator, unattended, 2026-12-19: record-format
  question, listed in PROGRESS.md).
- An edit of a descriptor in the reserve VDS names it by kind 2 with `reserve`; an edit that must hit both copies says so.

## 6. Objects and granularity

Record-format section 11.

- Objects: volume recognition sequence; anchor; volume descriptor sequence (PVD, IUVD, PD, LVD, USD, TD, VDP); logical volume
  integrity; partition map and its partition (sparing tables, VAT, metadata files); file set; file (ICB tag, FE or EFE, allocation
  descriptors, allocation extent descriptors, in-ICB data); directory (FID stream); name (d-string, compressed unicode); symlink
  path; extended attribute space; stream directory; space structures (bitmap, table, partition integrity).
- Granularity: one case per on-disk form class that changes how a reader interprets the structure: a layout, a size class, which
  fields are valid, which mapping or algorithm applies, and the revision where the form differs by revision. Plain data (counts,
  timestamps, identifiers, labels) gets one representative case and its edges.

## 7. Format-specific rulings

- The revision a form needs is a setting in `requires` (`mkudffs:--udfrev=0x0250`) where a writer option fixes it, otherwise a
  `prose` variant naming the revision (orchestrator, unattended, 2026-12-19).
- A descriptor whose tag checksum, CRC or location is wrong is read by Linux as absent (`udf_read_tagged` returns nothing): such
  breaks are invariants; a form valid by the specification but that Linux refuses is a case with `expected.reader` refused, and
  the specification's view in `notes`.
- Block sizes 512, 1024, 2048 and 4096 are in; each changes the VRS step and the anchor scan, so each is a `UDF-BLOCK` case.
  Sizes 8192 to 32768, which `mkudffs` writes and Linux refuses, are one case (UDF-VAL-BLOCK-007).
- A form only part of which is buildable (one half of a stub) is split: the buildable half is the case, the rest a separate case
  with `confidence` as the evidence allows or, if no reader can meet it, dropped with a reason.
- Where Linux refuses a read-write mount and the read-only mount warns and continues, `expected.reader` is the read-only result
  and the rw refusal goes in `notes`.
- A revision that only a field edit produces is a `prose` variant naming the revision, and the edit sets the revision fields
  (domain identifier suffix, LVID implementation use minimum and maximum revisions) as one edit group.
- Bad tag checksum, CRC or location are invariants (above); a typed stub that only breaks one of these is moved to the invariants.
- Where two traces disagree on what Linux does (4096-byte blocks on 7.3: the mkudffs and linux-file traces), `expected` follows
  the trace of the reader's own code (linux-file) and the disagreement goes in `notes` with both pointers, for Phase 2.
- The checker of metadata-partition and VAT volumes is `udfinfo` like any other; where its reading is unknown, `unobserved`.

## 8. Scoped view keys

The fixture view's keys that only UDF has (`_shared/fixture.md` section 4), one row per key: `REGISTRY` of
`.claude/skills/corpus-udf/scripts/phase2.py`, which a key the observer adds goes into as well. Not yet reviewed by the user.

- **Source** is `reader` for all of them: the UDF driver of the pinned kernel in the build VM, on a read-only mount. The driver has no
  ioctl for flags, generation, extents by range, label or UUID, no extended attributes and no birth time; the common `label` key is the
  primary volume descriptor's volume identifier (`UDF_GETVOLIDENT`). What the disk itself holds is in the tally (`facts.md`); the
  second oracle compares the pairs named in the Meaning column (a `pairs with` note), and label, type, mode, owner, link count, size,
  times and symlink target.
- **The block size the mount settled on** is `udf:statfs_bsize`; the size it began to try at, without `bs=`, is
  `udf:device_block_size`. A design names `bs=` in its mount options unless the search itself is the case.
- **Read-only is normal** where `udf:write_allowed` is `no`: the driver reads the volume and allows no read-write mount.
- **Kind** as in ext4's section 8: `named`, `number`, `text`, `object`.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `udf:blksize` | Entry: statx stx_blksize | `number` | bytes | `reader` |
| `udf:blocks` | Entry: statx stx_blocks (logicalBlocksRecorded, inode.c udf_read_inode); pairs with the fact udf:inode.blocks | `number` | 512-byte units | `reader` |
| `udf:device_block_size` | Volume: ioctl BLKSSZGET of the disk the volume was mounted from: the first block size a mount without bs= tries | `number` | bytes | `reader` |
| `udf:ea_block` | Entry: ioctl UDF_GETEABLOCK (file.c udf_ioctl: the extended attribute space); file and dir only, null when it is empty | `text` | hex, as stored | `reader` |
| `udf:ea_size` | Entry: ioctl UDF_GETEASIZE (file.c udf_ioctl: lengthExtendedAttr); file and dir only, null otherwise; pairs with the fact udf:ea.length | `number` | bytes | `reader` |
| `udf:fibmap` | Entry: ioctl FIBMAP of every block of the file size (inode.c udf_bmap); file only, null for data in the ICB, which the driver does not map; pairs with the fact udf:ad.runs. This is where a sparse file shows its holes: the driver has no SEEK_HOLE of its own, the generic answer is that the whole file is data, so content.holes is always [] and content.sha256 covers the zeros of the holes | `object` | list of {logical, physical, length} in blocks of the volume, unmapped blocks (holes) left out; {not_read: N} last when N more blocks were not asked for | `reader` |
| `udf:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c udf_show_options) | `named` | list of option words as the driver prints them | `reader` |
| `udf:rdev` | Entry: statx rdev major and minor, for a device node, null otherwise (the device specification attribute); pairs with the facts udf:ea.device_major and udf:ea.device_minor | `number` | [major, minor] | `reader` |
| `udf:statfs_bavail` | Volume: statfs f_bavail (f_bfree) | `number` | blocks | `reader` |
| `udf:statfs_bfree` | Volume: statfs f_bfree (super.c udf_count_free: the LVID's count, else the bitmap or table counted; 0 on a virtual partition) | `number` | blocks | `reader` |
| `udf:statfs_blocks` | Volume: statfs f_blocks (the length of the file set's partition, super.c udf_statfs); pairs with the fact udf:pd.length | `number` | blocks | `reader` |
| `udf:statfs_bsize` | Volume: statfs f_bsize, the block size the mount settled on (the given bs=, else found from the device's logical block size upward); pairs with the fact udf:vol.block_size | `number` | bytes | `reader` |
| `udf:statfs_ffree` | Volume: statfs f_ffree (f_bfree) | `number` | count | `reader` |
| `udf:statfs_files` | Volume: statfs f_files (the LVID's files plus directories plus f_bfree); pairs with the facts udf:lvid.files and udf:lvid.dirs | `number` | count | `reader` |
| `udf:statfs_flags` | Volume: statfs f_flag of the read-only view mount | `named` | list of ST_* names, lowercase | `reader` |
| `udf:statfs_frsize` | Volume: statfs f_frsize | `number` | bytes | `reader` |
| `udf:statfs_namemax` | Volume: statfs f_namemax | `number` | bytes | `reader` |
| `udf:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own | `named` | list of STATX_ATTR_* names, lowercase | `reader` |
| `udf:write_allowed` | Volume: whether the driver allows a read-write mount: a remount to read-write (super.c udf_reconfigure) succeeds, or fails with EACCES because the volume can only be read (UDF_FLAG_RW_INCOMPAT) | `named` | yes or no | `reader` |
