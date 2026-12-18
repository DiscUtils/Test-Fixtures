---
name: corpus-invariants
description: Phase 1 of the disk format conformance corpus, second artifact - discover the rules a format's on-disk structures must satisfy (checksums, bounds, counts, tree shape, redundant copies, no loops) as numbered failure scenarios, each with the exact edit that breaks it and what the reference reader and checker are expected to do. Use this when asked about corruption handling, validation, strict or lenient reading, failure or error cases, robustness tests, fsck problem codes, redundant copies, or what a reader should do with a damaged volume.
---

# Invariants: the failure scenarios

The feature catalog (`corpus-discover`) lists the forms the writers produce. This skill lists the other side: the rules those forms
obey, so a reader can be tested on what happens when one is broken. It is part of Phase 1 and writes `catalog/<fs>/invariants.jsonl`.

Flipping any bit is a failure, which would make trillions of cases. Almost every flip breaks one of a few hundred rules, so the
catalog counts rules, not bits: one record per rule. Random bit flips are left to fuzzing (`corpus-consume`).

As in discovery, recall comes first, and Phase 2 settles the behaviour by building each break. What must be exact is the break
itself: the structure, field, offset, size and checksum handling, because Phase 2 runs it as written.

Read [../_shared/conventions.md](../_shared/conventions.md) first: roles and the review pipeline (section 0), the scope (section 7).
The invariant record, its `break`, the reader and checker words and placement are in
[../_shared/record-format.md](../_shared/record-format.md) (sections 3, 4, 5, 7 and 8) and apply to every record; the catalog's
`rules.md` section 3 gives the checker's verdict mapping.

## Record behaviour, not a policy

Whether a reader stops or carries on when a rule is broken is the reader's policy. The corpus records what the reference programs do,
and a consumer derives its own policy. Per invariant:

- **What the reference reader does**, per path where they differ (`read`, `write`, `mount`), in the reader words of record-format
  section 7; a reader that misses the break is `not-detected`, never `reads-as-valid`. A check made only on allocate, free or
  lazy-init paths is a `write` entry. When it depends on a mount option or volume setting (ext4 `errors=`), say so in `depends_on`.
- **What the checker does** on its one repair run, if the format has one, in the checker words of record-format section 7 (the
  verdict plus the view diff), with the problem code where there is one; a checker that ends clean is `not-detected`, never
  `no-change`. A checker entry is left out when the format has no checker.

Write what the sources say, with a pointer to the check site or the document; `unobserved` where they do not say. Phase 2 observes it.

## Where the rules come from

Lists extracted by script into `.corpus-work/<fs>/lists/invariant/*.tsv`, each row with a `key` column (`item|group|value`), so the catalog
can be mapped for completeness:

- **The checker's problem table**, where the format has a checker. Ext4: `e2fsck/problem.c`, every inconsistency e2fsck knows. XFS:
  the `do_warn` and `do_error` sites of `xfs_repair`. FAT: the messages of `fsck.fat`. Each code maps to an invariant or is set
  aside with a reason.
- **The reader's own checks.** Every site that reports corruption (ext4: `ext4_error`, `-EFSCORRUPTED`, `-EFSBADCRC`) and every
  validation function. A closed driver's documented error codes and event messages take their place. SquashFS has no checker: its
  invariants come from the reader's checks (the error paths of `fs/squashfs` in the kernel, and `unsquashfs`) and the format
  documents.
- **Specification requirements.** For a specification, `spec-anchors.py` writes the MUST, SHOULD and MAY sentences to
  `lists/invariant/spec-rules.tsv` (and the layout rows, which give the break offsets, to `lists/on-disk/spec-layout.tsv`). A MUST or
  SHALL sentence about stored bytes maps to an invariant; SHOULD and MAY are leads (record-format section 3).
- **Checksums and redundant copies.** Every checksummed structure is an invariant ("checksum matches"); every duplicated structure
  (backup header, second region table, footer copy) gives "the copies agree" and "one copy is bad", where `uses-redundant-copy` is the
  usual action.
- **Reserved or unused fields.** One invariant per field group: non-zero bytes there (conventions section 7).
- **The checker's test suite**, where the format has a checker. Ext4: e2fsprogs `tests/`, mostly a damaged image plus the expected
  repair; XFS: fstests. Each test is an example of one or more invariants; point to it.
- **Leads from discover.** Forms no writer produces that the reference reader or checker refuses or repairs, and the `invariant`
  and `out-of-limit` rows of `variation.tsv`.

The extractors follow corpus-discover step 2.

## Workers

| Step | Unit (kind) | Writes (worker output under `.corpus-work/<fs>/invariants/`) | Model |
|---|---|---|---|
| 1. Lists | one script unit per source list above that the format has | its extractor (in `.claude/skills/corpus-<fs>/scripts/invariants/`), its TSV in `.corpus-work/<fs>/lists/invariant/` | Sonnet |
| 2. Enumerate | two produce units per area: by list item and by structure | `enumerate-<pass>/<area>/out.jsonl` (stubs, provisional keys) | Sonnet |
| 2. Union | script unit: `union.py`, then `find-dups.py --decisions`; one produce unit per area decides the pairs | IDs, `dups-decided.tsv` | Haiku / Sonnet |
| 3. Elaborate | one produce unit per 10-15 stubs, after the reader traces (corpus-discover step 3b): `expected.reader` and `expected.checker` from `traces/reader-*.md`, the break from the base layouts, each record checked against them in the unit as in corpus-discover step 4b | `elaborate/<unit>/out.jsonl` | Sonnet |
| 4. Map | script unit `unmapped-anchors.py --fs <fs> --lists-dir .corpus-work/<fs>/lists/invariant`; one produce unit per list with unmapped keys | `map-<list>/out.tsv` | Haiku |
| Review | step 3: `"review": "sample"` with the trace sections in the packet (conventions section 0, "Review rounds"). Steps 2 and 4: the same, with the completeness question as the unit's check | `<step>/<unit>.re-review/`, `<step>/<unit>.review-<i>/` | Sonnet |
| Merge | script unit `merge.py`; `set-open.py` for disputes and user questions | `invariants.jsonl`, `map.tsv` | Haiku |

Enumeration works as in corpus-discover step 3: a stub is a provisional key, the rule in one line, its list keys and one pointer;
`union.py` matches the two passes, reports the stubs only one pass found (recall) and allocates the IDs. Use the same areas as
discover. Every brief starts from [../_shared/brief-template.md](../_shared/brief-template.md).

## The record

One JSON object per line in `catalog/<fs>/invariants.jsonl`, IDs `<FS>-INV-<AREA>-<NNN>`, as record-format section 3 defines it,
with its example. What matters most here:

- **`rule`** describes valid images: every form a writer produces stays inside it, and an exception stays only when it names the
  writer-made case that would otherwise fall outside (record-format section 3).
- **`break`** is how Phase 2 builds the failure image: one element, or a list of elements that are different broken states, each
  naming in `exercises` the `expected` entries it exercises (record-format section 4). Its offsets and sizes come from the
  struct-field or layout anchors and are exact; an allocator-placed structure is located by one of the format's reference kinds;
  `checksum` is always `recompute`, `leave-stale` or `none` (record-format section 5). Its base is a case in which the edited
  structure exists. It lists in `also_breaks` the other invariants the edit breaks; a rule that no single edit can isolate keeps
  `also_breaks` and says why in `notes`.
- **One rule, one record**; a form a writer produces is never an invariant (record-format sections 2 and 8).

## Done means

- `lint-catalog.py catalog/<fs>/invariants.jsonl --done` reports nothing: schema and action vocabulary, links resolve, no duplicate
  ID, every live invariant has a `rule`, a `break` with exact edits, and at least one `expected.reader` entry; no `open` entry
- `check-citations.py` finds every pointer, in `invariants.jsonl` and in every list in `.corpus-work/<fs>/lists/invariant/`
- `unmapped-anchors.py --fs <fs> --lists-dir .corpus-work/<fs>/lists/invariant` reports nothing:
  every key of every list from step 1 maps to an invariant or a reason
- `find-dups.py --decisions catalog/<fs>/dups-decided.tsv --done` exits 0
- `lint-catalog.py catalog/<fs>/README.md` reports nothing: the sections of conventions section 1 in order, and a Features line
  for every case feature prefix and invariant area in use, none for one that is not
- `driver.py status` shows no open unit, and every fix unit passed `check-fix-scope.py`

## Report

Update `catalog/<fs>/README.md` (conventions section 1; rewrite, never append): invariants by area and by expected reader action
under State, what is left under Known gaps, any rule whose behaviour depends on a mount option or setting under For the next phase,
and a Features line for every invariant area.
Items set aside go to the user in your message.
