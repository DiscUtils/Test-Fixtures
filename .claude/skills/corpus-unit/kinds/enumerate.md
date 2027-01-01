# Kind: enumerate (step 3)

Finds candidates, never records. Completeness is asked here; whether a candidate becomes a case is asked in step 4. Five parts; the brief names one. No packet: filter lists and
records with a script or `rg`.

**Read, by heading:** the rule book, whole; record-format 9 and 10; in `rules.md` the areas, scope, objects and rulings; `areas.tsv`; `causes.md`, when it is there.

## A candidate line (common to all parts and kinds)
One JSON line, nothing else (a `notes` with the route, for older forms):

```
{"id": "P1-12", "key": "dir name 255 chars over 3 entries", "area": "DIR", "kind": "candidate", "scenario": "A name of 255 characters fills 3 directory entries",
 "mistake": "A reader that stops after the second entry shows a name cut short", "anchors": ["dirent|fields|name"], "pointers": ["linux:fs/example/dir.c:421 parse_name"]}
```

- `id` is provisional: a prefix and a number in the order found. `key` is a few plain words, unique, without a comma, never a case name. `area` is a word of `areas.tsv`.
- `kind`: `candidate`, or `recipe` for what a writer does (resize, convert, compact), which has no `mistake`; the forms it leaves are candidates of their own.
- `scenario`: what is on the disk, valid or broken, with the variant or writer when the form depends on it. `anchors`: keys of the lists, none when no list has the form.
- `mistake`: the sentence of rule A2, both halves. "Differs from Linux" is none where a document defines the format. No sentence: no line, but a row in `no-mistake.tsv` (`form
  pointer why`).
- Two forms with the same mistake in the same code are one line. Do not guess a class: the judges must not see one.

## Parts pass-1 and pass-2: one area, twice, blind to each other
**Brief supplies:** the area, its paths and list files, leads files. Pass 1 walks the lists, on-disk and invariant, row by row; pass 2 reads the source files and structures field
by field, and looks up the keys afterwards. All kinds of form at once: valid, damaged, guard, check.

- For each structure, field, flag and value: in how many ways can it stand on the disk, and where does a reader's interpretation change? Each such form is a candidate, and each
  side of each threshold. A field of plain data gets one typical form and its edges. An option is never a candidate.
- For each place where the original program accepts more than the text and gives it a meaning (the reader trace marks them): one candidate per leniency.
- For each row of a checks list: read the check at its `ref` and write the form that it catches, one line per rule, not per place that tests it. For each structure that a reader
  walks or sizes: loop, pointer outside, zero, too large. For each key of `causes.md` in the area: the state it leaves. Then the magic, versions and checksums.
- A form of another area is a line in `leads.md` (`area form pointer`). A lead of the brief that gives no line: say why.
- What depends on a version (a changed default, a removed option, a migration) is also a line in `ledger-candidates.jsonl`: `{"case": "<key>", "what": "<what changed, and when>",
  "pointers": [...]}`.
- Pass 1 also writes `rows.tsv` (`key what`) for each checks row that no line names: the line or case that covers it, `other-area:<area>`, `memory`, or `not-relevant: <why>`.

**Output:** `out.jsonl` (`P1-<n>` or `P2-<n>`), `no-mistake.tsv`, `rows.tsv`, `leads.md`, `ledger-candidates.jsonl`. **Gate:** `apply-pass-review.py --check <out>`.

## Part older: forms of older writers
**Brief supplies:** the older release and its source, its change points, the diff of the lists (kind `lists`, older-tags), the first free ledger number. For each change ask 1
to 3 in order and stop at the first yes, then 4; check the answer against the traces, and find code by symbol:
1. Are the bytes on disk the same? Then there is no candidate. A feature that is merely new is no change.
2. Can the latest writer still make the old form by an option? Name the option. This deserves real effort: an option costs far less than an old driver.
3. Else an older writer makes it: name writer and release, from the source at that tag. Say whether the latest reader still reads it.
4. Does a newer driver change the volume by mounting it? Then the migrated, mixed and half-changed states are candidates too, and the disk is kept as
   it was before the mount.

**Output:** `out.jsonl`: a ledger row per change (`<FS>-V-<NNN>`, fields in corpus-discover 3d, nothing else; `cases` has the keys of the candidates; why goes in `notes`); `stubs.jsonl`: the candidates (`S-<unit>-<n>`,
the route in `notes`, pointers with `@<tag>`). **Gates:** `lint-catalog.py <out> --kind ledger --catalog catalog/<fs>` and `check-citations.py`.

## Part variation: one object, all its dimensions
**Brief supplies:** the object and its slug. This table is the test of completeness. Write `rows.tsv` with the columns and rules of record-format 10: first the `members`, every
struct of the on-disk lists that belongs to the object; then every dimension with its classes, or one `n/a` row with a reason; one `typical:` class each; both sides of each
boundary. Search cases and candidates under other wording before you call a class empty. An empty class becomes a line in `stubs.jsonl` (`V-<object>-<n>`), whose id stands in
`ids`. A form in `set-aside.tsv` (dropped by the passes for want of a mistake) points at the nearest class, unless you can answer its `why`.

## Part interactions: one field, area or pointer that several features share
**Brief supplies:** the resource and the features. Test components, not combinations: a pair is a candidate only when a reader that gets both alone right gets the pair wrong, and
`mistake` says how. **Output:** `interactions.tsv` (`resource features ids verdict`; verdict `held`, `new-stub I-<resource>-<n>` or `no-interaction: <why>`), one row per
combination, and `stubs.jsonl`.

## Before you finish
Ask of each object of your slice: could a real or a damaged image fall outside everything listed? Each yes is a line. Every row of your lists is in an `anchors` or in `rows.tsv`.
`log.md` has a `READ` line per source file and `RECORDS <n>`. **Counts:** lines by area and kind, forms without a mistake, leads for other areas.
