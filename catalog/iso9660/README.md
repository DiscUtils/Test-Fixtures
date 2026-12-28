# iso9660 catalog

## Format

ISO 9660, the filesystem of CD-ROM and of most `.iso` files, with its extensions Joliet and Rock Ridge (on SUSP), zisofs, multi-session discs and El Torito boot records.
The authorities are ECMA-119 6th edition, which holds Joliet as its Annex C, and for the extensions the documents SUSP 1.12, Rock Ridge 1.12 and El Torito 1.0 (class `specification`, `sources.json`). Zisofs has no such document: its cases rest on the description in libisofs `doc/` and on the programs.
Linux `fs/isofs/` is the reference reader and writes nothing; there is no checker.
Each case in `cases.jsonl` is one on-disk form a reader must handle; each record in `invariants.jsonl` is one rule every valid image obeys, with the edits that break it.

## Current as of

Phase 2 is done (2026-12-29). Phase 1 was accepted at the wave limit: three audit waves ran, and the third still found gaps. The sources are pinned in `sources.json` (Linux v7.3, libisofs and xorriso 1.5.8.pl02, mkisofs 2024-03-21, genisoimage 1.1.11, libarchive 3.8.12, the netbsd-10 branch).

## State

### Fixtures

- **Images:** 204 fixtures (64 valid, 140 broken), one disc each, all built clean, in `images/iso9660` of the image store. `fixture-plan.md` lists them.
- **Held:** all 229 cases and all 121 rules (`checklist.tsv`, `coverage.md`).
- **Expected answers:** each manifest has its `expect` block, one answer for each case. The right reader `isoread.py` differs from Linux on many discs, as Linux reads no path table, no interleaved file, no enhanced tree, no attribute record and no boot catalog; `expect.tsv` has each correction with its reason. A sample of the reasons was held against the standards by a second reader (Fable), which changed ten answers.
- **Not compared:** `not-compared.tsv` (of a plain or Joliet tree also owner, mode, links and the two other times), and the `not_compared` rows of `expect.tsv`, where the disc has two values and no document ranks them.
- **Wrong readers:** `mistakes*.py`; of 381 pairs of image and case, 310 are proven. The rest is in `proof-kinds.tsv` and `not-covered.md`. INV-ELTORITO-001, -002, -005, -009 and -010 are proven by a reader that refuses the whole disc for a fault of its boot catalog: the mistakes that their records name give what the lenient answer has.
- **Checks that need words:** `written.py` finds no `differs`, but says nothing here: it does not follow a source tree through the ISO writers and calls everything `edited`. Each build held the content that it made against the listing itself (`observe.py --unexpected`), and `record-departures.py` holds each design against its record.

### Records

- **IDs:** permanent since 2026-12-28; `renumbered.tsv` maps the old ones that work files still use.
- **Rules:** `rules.md` is frozen as version 1 (record format 5) on the user's answers (SI-132).
- **Cases:** 229 records: rockridge 69, directory 38, volume 28, eltorito 27, file 25, joliet 15, zisofs 11, tree 9, session 7. Confidence 226 `sourced`, 3 `hypothesis`; 9 carry the route of an old writer release (`older:`). For 60 cases a field edit of a built image is the only route.
- **Invariants:** 121 records: rockridge 42, directory 25, volume 21, eltorito 10, joliet 9, file 7, zisofs 4, session 2, tree 1. Confidence 120 `sourced`, 1 `hypothesis`. They hold 245 breaks. `pruned.tsv` has the rules dropped by the reader test.
- **Recall:** every area had two independent passes. In the seven areas after the pilot they gave 183 forms: 138 found by both, 20 by the first alone, 25 (13.7%) by the second alone. The pilot's two areas gave 177, 120 by both, 18 (10.2%) by the second alone.
- **Whole re-review:** a second reader checked every record written after the pilot; 65 of 249 (26%) needed a correction, mostly a small omission.
- **Excess check, before the audit:** 229 live cases judged, then defended; 18 retired, each with the case that catches the same mistake.
- **Audit:** three waves (47 auditors, one more for folded variation rows) and three targeted waves (12). Confirmed, major and minor: wave 1 6 and 0, targeted 2 and 0; wave 2 6 and 4, targeted 2 and 0; wave 3 13 and 2, targeted 0 and 0. Judges rejected 3. Every record live then had an auditor by wave 2.
- **Sampled audit:** 78 of 170 changes read again: 16.3% with an error (95%: 11.9 to 20.7), 0.6% major (one, corrected). Most were pointers of retired cases, since carried over.
- **Blind gap review:** 14 readers of the sources listed 1200 needs without seeing the catalog: 831 held, 196 partly, 49 absent, 124 ruled out or no need. Judged: 4 missing forms and 29 widenings, all applied (28 records widened, 3 new cases).
- **Last review:** a Fable review of the changed records gave 7 findings; four corrected a record (ISO9660-VD-012 restored, ISO9660-INV-RRATTR-004, ISO9660-SUSP-004, ISO9660-FILE-016), three are questions of scope.
- **Runs:** every build route of the cases live before the audit that a pinned or packaged writer can make ran on 2026-12-27 (`run-lines.py`, `run-areas-a.py`, `run-areas-b.py`). The images hold the bytes that the records claim, and were read with Linux 7.3, libarchive 3.8.12 and xorriso 1.5.8.pl02. The breaks of the rules were made and read the same way (`run-breaks.py`). The notes were corrected from what was seen.
- **Variation:** 618 rows over 16 objects: 418 held by a case, 143 by an invariant, 42 not applicable, 15 out of limit.
- **Interactions:** the step after the enumeration added three pairs of features that can fail where both parts alone pass (ISO9660-INTERLEAVE-004, ISO9660-INTERLEAVE-005, ISO9660-ELTORITO-026); the enumeration had found others, such as ISO9660-INTERLEAVE-003 and ISO9660-SESSION-006.
- **Versions:** 10 ledger rows; the survey goes back to the first public release of each writer (`survey` in `sources.json`).
- **Map:** 1984 keys, 1166 to records and 818 not-relevant.
- **Source coverage:** every file under the source paths is pointed to, read, or set aside in `sources-skipped.tsv`.

## Known gaps

- The third audit wave still found 8 gaps and the check of folded variation rows 7, so some forms are probably still missing. The targeted wave after the last fixes found none.
- The auditors read 91 of 187 source slices (93 more were set aside as command line, input reading or out of scope). The 96 never read by an auditor are parts of 70 files, among them three slices of ECMA-119, `linux:fs/isofs/rock.h`, five of libarchive's writer, and parts of `ecma119.c`, `eltorito.c`, `fs_image.c`, `write_run.c`, `mkisofs.c`, `genisoimage.c` and `makefs/cd9660.c`. The passes before the audit and the blind review did read sources there.
- `run-lines.py` lacks the routes and files added since (ISO9660-SUSP-002, ISO9660-SUSP-004, ISO9660-SUSP-007, ISO9660-SUSP-008, ISO9660-ZISOFS-004 and the new cases).
- ISO9660-ZISOFS-010: LZ4 is left out, as the zisofs2-tools writer of 2020 and its format text of 2026 frame a block differently; XZ, Zstandard and bzip2 are settled.
- xorriso leaves duplicate, unsorted identifiers in the relocation directory of ISO9660-RRRELOC-006, against ECMA-119: a checker of rules ISO9660-INV-DIR-011 and ISO9660-INV-DIR-012 will report that image.
- Leads not followed: a multi-byte character cut between two pieces of a symlink target (ISO9660-RRLINK-005, ISO9660-RRLINK-006); a boot catalog pointer of 0 (ISO9660-INV-ELTORITO-003); an extent inside the volume but outside the image (ISO9660-INV-DIR-009).
- NetBSD, Windows and macOS were not run: what notes say of NetBSD rests on its code.
- Rock Ridge 1.09 and 1.10 are not in the sources: what differs there from 1.12 rests on the programs.
- ISO9660-ELTORITO-027 and ISO9660-VD-017 came last, from a second opinion on the finished catalog: their images were read with libarchive and xorriso, not mounted. ISO9660-ELTORITO-027 was made by the field edit only; its writer needs a genisoimage built from the unpatched source.
- The old writer releases of the past forms were not built; those forms are made by field edits of a current image, and their `older:` routes have not run.

- `not-covered.md` says what no wrong reader proves, and what is not from the writer that a record names. A person has not reviewed it.
- ISO9660-XAR-004: no source says which of its dates a listing shows, so its date is not compared; what is left, that the attribute record is no part of the file, ISO9660-XAR-001 shows too.
- ISO9660-INV-TREE-001: that a lenient reader falls back to the plain tree follows from the standard, but no sentence says it.

## For the next phase

- Published as the releases `iso9660-1` and `iso9660-2` (`docs/using-the-sets.md` says how to fetch them).
- A reader's boot entries are compared by `boot` in `expect`; the listing does not show them.
- iso9660-dirs-65536 is slow to list (its build needs `CORPUS_CASE_LIMIT=900`); iso9660-files-huge and iso9660-zisofs-huge are sparse discs with files of many gigabytes: read them by range.
- No Linux writer makes blocks below 2048 bytes, interleaved files or extended attribute records: field edits make them.
- On an image file Linux takes no session number: a later session is reached with `sbsector=`.
- `bsdtar` shows an image that its ISO reader rejects as an empty archive with exit 0.
- Give each reader a time limit: xorriso does not end within a minute on the session chain of ISO9660-INV-SESSION-002.

## Features

| Prefix | Area | Covers |
|---|---|---|
| `ISO9660-BLOCK` | volume | logical blocks below 2048 bytes |
| `ISO9660-DIR` | directory | directory records and extents, sector ends, order, depth |
| `ISO9660-ELTORITO` | eltorito | boot records, boot catalogs, boot images and the entry forms |
| `ISO9660-ENHANCED` | volume | the enhanced volume descriptor (ISO 9660:1999) and its tree |
| `ISO9660-FILE` | file | file sections, large and empty files, shared and unusual extents |
| `ISO9660-FLAGS` | directory | file flags, and what a plain tree has no value for |
| `ISO9660-INTERLEAVE` | file | files recorded in interleaved mode |
| `ISO9660-JNAME` | joliet | Joliet identifiers |
| `ISO9660-JOLIET` | joliet | the Joliet descriptor and its escape sequences |
| `ISO9660-NAME` | directory | identifiers of the plain tree: levels, version numbers, relaxed names |
| `ISO9660-PATHTABLE` | volume | path tables, for a reader that uses them |
| `ISO9660-RRATTR` | rockridge | mode, owner, links, device numbers, times, sparse files (PX, PN, TF, SF) |
| `ISO9660-RRLINK` | rockridge | symbolic links (SL) |
| `ISO9660-RRNAME` | rockridge | alternate names (NM) and the old RR entry |
| `ISO9660-RRRELOC` | rockridge | relocated directories (CL, PL, RE) |
| `ISO9660-SESSION` | session | discs of several sessions |
| `ISO9660-SUSP` | rockridge | system use entries, continuation areas, how the extension is recognised |
| `ISO9660-TIME` | directory | the 7-byte recording time and its zone |
| `ISO9660-TREE` | tree | which name tree gives the listing |
| `ISO9660-VD` | volume | the volume descriptors, their order, fields and dates |
| `ISO9660-XAR` | file | extended attribute records |
| `ISO9660-ZISOFS` | zisofs | files compressed with zisofs (ZF) |
| `ISO9660-INV-BLOCK` | volume | rules for logical blocks below 2048 bytes |
| `ISO9660-INV-DIR` | directory | rules for directory records and extents, sector ends, order, depth |
| `ISO9660-INV-ELTORITO` | eltorito | rules for boot records, boot catalogs, boot images and the entry forms |
| `ISO9660-INV-ENHANCED` | volume | rules for the enhanced volume descriptor (ISO 9660:1999) and its tree |
| `ISO9660-INV-FILE` | file | rules for file sections, large and empty files, shared and unusual extents |
| `ISO9660-INV-FLAGS` | directory | rules for file flags, and what a plain tree has no value for |
| `ISO9660-INV-INTERLEAVE` | file | rules for files recorded in interleaved mode |
| `ISO9660-INV-JNAME` | joliet | rules for Joliet identifiers |
| `ISO9660-INV-JOLIET` | joliet | rules for the Joliet descriptor and its escape sequences |
| `ISO9660-INV-NAME` | directory | rules for identifiers of the plain tree: levels, version numbers, relaxed names |
| `ISO9660-INV-PATHTABLE` | volume | rules for path tables, for a reader that uses them |
| `ISO9660-INV-RRATTR` | rockridge | rules for mode, owner, links, device numbers, times, sparse files (PX, PN, TF, SF) |
| `ISO9660-INV-RRLINK` | rockridge | rules for symbolic links (SL) |
| `ISO9660-INV-RRNAME` | rockridge | rules for alternate names (NM) and the old RR entry |
| `ISO9660-INV-RRRELOC` | rockridge | rules for relocated directories (CL, PL, RE) |
| `ISO9660-INV-SESSION` | session | rules for discs of several sessions |
| `ISO9660-INV-SUSP` | rockridge | rules for system use entries, continuation areas, how the extension is recognised |
| `ISO9660-INV-TIME` | directory | rules for the 7-byte recording time and its zone |
| `ISO9660-INV-TREE` | tree | rules for which name tree gives the listing |
| `ISO9660-INV-VD` | volume | rules for the volume descriptors, their order, fields and dates |
| `ISO9660-INV-XAR` | file | rules for extended attribute records |
| `ISO9660-INV-ZISOFS` | zisofs | rules for files compressed with zisofs (ZF) |

## See also

[rules.md](rules.md), the [record format](../../.claude/skills/_shared/record-format.md), the [glossary](../../.claude/skills/_shared/glossary.md) and the
[conventions](../../.claude/skills/_shared/conventions.md).
