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

- **The checker's problem table**, where the format has a checker (ext4: `e2fsck/problem.c`, every inconsistency e2fsck knows).
  Each code maps to an invariant or is set aside with a reason.
- **The reader's own checks.** Every site that reports corruption (ext4: `ext4_error`, `-EFSCORRUPTED`, `-EFSBADCRC`) and every
  validation function. A closed driver's documented error codes and event messages take their place. A format with no checker
  takes its invariants from the reader's checks (the error paths of the driver and of the other readers `rules.md` names) and the
  format documents.
- **Specification requirements.** For a specification, `spec-anchors.py` writes the MUST, SHOULD and MAY sentences to
  `lists/invariant/spec-rules.tsv` (and the layout rows, which give the break offsets, to `lists/on-disk/spec-layout.tsv`). A MUST or
  SHALL sentence about stored bytes maps to an invariant; SHOULD and MAY are leads (record-format section 3).
- **Checksums and redundant copies.** Every checksummed structure is an invariant ("checksum matches"); every duplicated structure
  (backup header, second region table, footer copy) gives "the copies agree" and "one copy is bad", where `uses-redundant-copy` is the
  usual action.
- **Reserved or unused fields.** One invariant per field group: non-zero bytes there (conventions section 7).
- **The checker's test suite**, where the format has a checker (ext4: e2fsprogs `tests/`, mostly a damaged image plus the expected
  repair). Each test is an example of one or more invariants; point to it.
- **Leads from discover.** Forms no writer produces that the reference reader or checker refuses or repairs, and the `invariant`
  and `out-of-limit` rows of `variation.tsv`: the `invariant-leads.md` files of discover's enumerate and elaborate units and the
  `invariants.md` files of its variation units. The orchestrator gathers them by area into `.corpus-work/<fs>/invariants/leads/<area>.md`,
  which step 2's pass by list item reads.

The extractors follow corpus-discover step 2.

## Which rules stay: the reader test

The corpus tests readers, so a rule is worth a record only when a reader can get it wrong. Every stub, from discover's steps and from this skill's, takes this test (kind `rule-classes`) after the union and
before `assemble-stubs.py --classes` puts it into the catalog (its one line and its structure are enough for most), and the ones that fail it are pruned there, before
anyone writes, reviews or audits them. What only the traces can show (`same-mistake`, breaks within a rule) is tested again after
elaboration, before the first audit wave. Ask what happens to a reader that only reads and does not notice the break:

| Class | The break | What happens to the rule |
|---|---|---|
| `reads-wrong` | makes it show wrong names, data, sizes or metadata, lose something, or miss the good redundant copy | stays |
| `unsafe` | makes it loop, crash, read outside a buffer or the volume, or allocate without bound | stays |
| `gate` | is a value that must stop or limit it: magic, version, feature bit, checksum, geometry | stays |
| `write-only` | is in a structure that only a writer or checker uses: free space and allocation maps, free counts, reverse maps, reservations | one rule per structure stays, the plainest one; the rest are pruned |
| `no-effect` | is in a padding, reserved, hint or statistics field | one rule per format structure family stays (a strict reader may wrongly refuse it); the rest are pruned |
| `same-mistake` | would catch only a reader mistake that another live rule already catches in the same code path | merged into that rule |

- `not-detected` by the reference reader is never a reason to prune: a silent wrong result is what a reader most needs a test for.
  Nor is a refusal by the reference driver a reason to keep: a read-write driver checks structures that a reader never opens.
- **Breaks within a rule** take the same test. A second break stays only if a reader could handle the first and fail on it, or the
  reference reader reacts in another way: zero, too large and overlapping differ; five invalid values of one field do not.
- In doubt the rule stays.
- One rule is one mistake of a reader, not one field, bit or value. Fields that a reader checks in one place, for one reason, are one rule.
- A pruned stub never enters the catalog; a rule pruned after elaboration is retired as `out-of-scope` (or `duplicate` with `moved_to`). Either way `catalog/<fs>/pruned.tsv` gets a line `ID, class,
  rule in one line, reason, kept instead`. The list outlives renumbering; audits and list mapping take it as the reason that a rule has no
  record.
## Workers

| Step | Unit (kind) | Writes (worker output under `.corpus-work/<fs>/invariants/`) | Model |
|---|---|---|---|
| 1. Lists | one script unit per source list above that the format has | its extractor (in `<unit>/scripts/`, installed by the orchestrator into `.claude/skills/corpus-<fs>/scripts/invariants/`), its TSV in `.corpus-work/<fs>/lists/invariant/` | Sonnet |
| 2. Enumerate | two produce units per area: by list item and by structure | `enumerate-<pass>/<area>/out.jsonl` (stubs, provisional keys) | Sonnet |
| 2. Union | script unit: `union.py --existing catalog/<fs>/invariants.jsonl`, then `find-dups.py --all-areas --decisions` over the union output and `catalog/<fs>/invariants.jsonl` (discover's seeded INV stubs: same-area duplicates are proposed too); one produce unit per area decides the pairs and merges the stubs | IDs, `dups-decided.tsv`, `dups/<unit>/merged.jsonl` | Haiku / Sonnet |
| 2b. Reader test | one `rule-classes` unit per area, on the merged stubs: the class of each ("Which rules stay"); a second one reads the pruned ones and puts back what a reader can get wrong. Then `assemble-stubs.py --classes ... --seed` | `rule-classes/<area>/classes.tsv`; `pruned.tsv` by the script | Sonnet |
| 3. Elaborate | one produce unit per 10-15 stubs (the chunks `assemble-stubs.py` cuts per area, `stubs/elab-inv-<area>-<n>.jsonl` listed in `stubs/chunks-<batch>.tsv` for `driver.py add --records`: the stubs of this step's own passes and the invariant stubs of discover's enumeration), after the reader traces (corpus-discover step 3b): `expected.reader` and `expected.checker` from `traces/reader-*.md`, the break from the base layouts, each record checked against them in the unit as in corpus-discover step 4b | `elaborate/<unit>/out.jsonl` | Sonnet |
| 4. Map | script unit `unmapped-anchors.py --fs <fs> --lists-dir .corpus-work/<fs>/lists/invariant`; one produce unit per list with unmapped keys | `map-<list>/out.tsv` | Haiku |
| Review | step 3: `"review": "sample"` with the trace sections in the packet (conventions section 0, "Review rounds"). Steps 2 and 4: the same, with the completeness question as the unit's check. The first dispatch of a step queues a small first wave (a few units per area), re-reviewed whole; the rest is queued once its correction rate is below 10% (else the brief or lessons are fixed first), and `--step-loop` runs it | `<step>/<unit>.re-review/`, `<step>/<unit>.review-<i>/` | Sonnet |
| Merge | script unit `merge.py`; `set-open.py` for disputes and user questions | `invariants.jsonl`, `map.tsv` | Haiku |

Enumeration works as in corpus-discover step 3: a stub is a provisional key, the rule in one line, its list keys, one pointer and its `mistake`;
`union.py` matches the two passes and allocates the IDs (`kind: invariant` in every stub, `feature` `<FS>-<AREA>`); the recall measure
is the per-area count after the duplicate units' decisions (corpus-discover step 3), and `assemble-stubs.py --seed` seeds the merged
stubs into `invariants.jsonl` as there. The invariant stubs of discover's enumeration are in `invariants.jsonl` and in that stub file
already, with `<FS>-INV-...` IDs; this step's `union.py` numbers after them (`--existing`), and its passes read the leads of the
section above for what discover did not make a stub. Case stubs that are rules are
numbered and retired before this step by `case-to-rule.py` (corpus-discover step 4), so their rules are in `invariants.jsonl` too. After the union's stubs are seeded, one fix unit
reads the duplicate units' `case-leads.tsv` (`case ID<TAB>rule ID`) and retires those cases as `moved-to-invariant`. Use the same areas as discover.

**Briefs** are references to the worker method (`../corpus-unit/SKILL.md`; the method of each unit is its kind file):

| Step | Brief: kind | The brief supplies |
|---|---|---|
| 1. Lists | `inv-lists` | the list and its source, tags, host tools |
| 2. Enumerate | `inv-enumerate` | area and features, pass, list files and source files of the pass, the leads file |
| 2. Union | `inv-dups` | area, union folder |
| 2b. Reader test | `rule-classes` | area, the folders with the merged stubs |
| 3. Elaborate | `inv-elaborate` | area, stub chunk; run lessons go in `lessons/inv-elaborate.md` |
| 4. Map | `inv-map` | the list, `keys.txt` |
| Review, settle, fix, xref | none (driver-made units use `review`, `re-review`, `settle`, `fix`, `xref`) | step 2 and 4: the plan's `briefs` entry names the completeness question as the unit's check |

The gate of the enumeration is `apply-pass-review.py --check {out}`; the pass by list item also has `inv-rows-check.py --dir {folder} <its list files>`: every list row ends in a stub's `anchors` or a `rows.tsv` line, so a unit that walks only part of its rows fails rather than passing as done.

Every step that writes invariant records (elaborate, and their fix, settle and lint-fix units) runs its citation gate with
`--sites`: `check-citations.py {out} --sources catalog/<fs>/sources.json --sites`. An invariant's pointer names the check site, the
`if` or the error call, on one line; `--sites` fails a single-line pointer on a definition, a brace, a comment or the middle of a
statement other than a condition or an error call, and one whose quoted message is not in the cited statement. It names the line to
cite where it can; for a definition, find the `if` inside it.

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
- `check-citations.py` finds every pointer, in `invariants.jsonl` and in every list in `.corpus-work/<fs>/lists/invariant/`;
  `check-citations.py catalog/<fs>/invariants.jsonl --sites` is run and its count logged (not yet a done condition)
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
