# Record format

**Version:** 6. Every field of a case, every allowed value, and the tables beside the records. What becomes a case, its class, its name and what its
answer must hold are in [case-rules.md](case-rules.md) and nowhere else.

A brief names the sections a unit needs; a run plan names them as `rf<n>`. Each format's `rules.md` names the version it follows (`**Record format:** version 6`) and
holds only what this file leaves to the format ([rules-template.md](rules-template.md)). A new version comes from a user decision only.

| Section | What it holds |
|---|---|
| 1 | The record |
| 2 | Fields of a class: `cause`, `guard`, `check` |
| 3 | Build routes |
| 4 | Field edits: exact places, references, checksums |
| 5 | `requires`, `excludes`, `variants` |
| 6 | `expected`: the answer |
| 7 | What readers and checkers did: `readers.tsv` and its words |
| 8 | Writers and their roles |
| 9 | Candidates, gaps, areas and names |
| 10 | The variation table |

## 1. The record

One JSON object per line in `catalog/<fs>/cases.jsonl`, sorted by ID. One record is one sentence; a record with a class other than `VAL` is one image.

```json
{"id": "FAT-GRD-CHAIN-042", "class": "GRD", "area": "CHAIN",
 "scenario": "The FAT chain of /a.bin leads from its last cluster back to its first",
 "mistake": "A reader that follows the chain to its end mark never stops, and its user sees a hang",
 "build": [{"by": "field-edit", "base": "FAT-VAL-CHAIN-001", "checksum": "none", "how": "/a.bin has 3 clusters, 5 to 7; no FAT copy is left as it was",
            "edits": [{"structure": "FAT entry of cluster 7", "field": "next", "offset": 14, "size": 2, "value": "u16le 5"}]}],
 "guard": {"structure": "FAT chain of a file", "kind": "loop"},
 "expected": {"result": "error-on-access", "basis": "defined", "fails": "the content of /a.bin behind its third cluster",
              "still_reads": "every other file, and the first three clusters of /a.bin", "shows": "/a.bin is listed with its size"},
 "pointers": ["linux:fs/fat/cache.c:234 fat_get_cluster"]}
```

| Field | Of | Meaning |
|---|---|---|
| `id`, `class`, `area` | all | the name and its words (case-rules, "Names") |
| `scenario` | all | one line, no hedging: what is on the disk. Never an operation, a program's behaviour or a rule |
| `mistake` | all | the one sentence of case-rules A2, both halves: what a careless reader does, and what its user sees |
| `build` | all | a list of routes, the first is the one built (section 3) |
| `expected` | all | the answer (section 6) |
| `cause`, `guard`, `check` | DMG, GRD, CHK | section 2 |
| `pointers` | all | where it comes from: `[source:]path:line[-line][@tag] symbol`, `<source> <section>`, a commit, or an anchor key; no spaces in a path. Point at the place a builder looks first. A lead, not a proof |
| `old` | renamed cases | the names it had, `<ID>` or `<ID>#<number of the broken image>` |
| `requires`, `excludes`, `variants` | when needed | settings (section 5) |
| `files` | several files | `[{"role": "image"}, {"role": "parent", "case": "<ID>"}]`; roles `image`, `descriptor`, `extent`, `parent`, `log`, `journal`, or one that `rules.md` names |
| `device` | when the place of a structure depends on it | `{"sector_size": 4096, "length": "<bytes, or words>"}` |
| `reader_parameters` | when a reader's choice changes the answer | `{"oem_code_page": "cp437"}` |
| `lookup` | when matching names is the point | `[{"name": "README.TXT", "opens": "subject"}, {"name": "readme.txt", "absent": true}]` |
| `anchors` | optional | the anchor keys it covers |
| `open` | while something is undecided | `[{"question", "kind": "user" or "dispute", "unit"}]`, written by `set-open.py` |
| `notes` | optional | anything else a builder or reviewer needs; never the mistake |

A state on disk has one record. A volume setting of which a reader must handle every value is one case with `variants`. Several writers of one form are several
routes. What a writer does (resize, compact, convert) goes to `writer-recipes.jsonl` (`{"id": "<FS>-R-<NNN>", "what", "writer", "options", "pointers", "forms"}`); what it leaves
on the disk are cases.

## 2. Fields of a class

- **`cause`** (DMG): `{"kind": "a".."e", "key", "written", "not_written"}`. `kind` is the letter of case-rules B; `key` names the line of
  `catalog/<fs>/causes.md` that describes it; `written` and `not_written` say what reached the disk and what did not. Kind `e` also has
  `reference`: the program, its version and the bug report, source line or checker test.
- **`guard`** (GRD): `{"structure", "kind", "bound"}`. `structure` is the name of a row of `locators.tsv`; a structure that is walked (a chain) has a row too, size empty. `kind`
  is `loop`, `outside` (a pointer), `zero` (a zero or impossible size or divisor), `past` (a length or count), `escape` (a name or link target that leads out of its folder) or
  `seen` (a real reader hung or crashed on something else; then also `reader`, with its version). `bound`, for `outside` and `past` only: `container`, `volume` (end of the volume
  or file) or `wrap` (the arithmetic wraps).
- **`check`** (CHK): `{"kind": "magic" | "unknown" | "checksum", "of"}`. `of` is the structure that carries the version, type or feature, or the kind of checksum.

`lint-catalog.py` counts them against the limits of the rule book.

## 3. Build routes

- `{"by": "writer", "writer", "options", "era", "how"}`: the writer as `sources.json` spells it, the options as they are run, `era` `latest` or `older:<writer> <release>` (enough
  to choose an environment), the steps in prose.
- `{"by": "field-edit", "base", "edits", "checksum", "how"}`: a base (a case, or `fresh image` with writer and options in `how`) in which the edited structure exists, each edit
  `{"structure", "field", "offset", "size", "value"}`, and the checksums (section 4).

Rules:
- **Every route leaves the form in `scenario`**, and a reader treats the results the same. A route that leaves another form is dropped, or its form is a new candidate.
- **A form that a writer leaves only by a crash, a race or many repeats** is built by the edit that writes the same bytes; the crash is a further route that names the cut point
  (after which write, before which), and the edit equals the state there.
- **Actions go in `how`** (an ioctl, a mount at one moment, a file created, a value that only makes the form fit a small image, labelled as a choice). Settings go in `requires`.
- **A condition of the host or of how a tool was built** stands in `how` after `Host:`. It must hold on the format's standard build host.
- **Each route is checked against the trace of its tool** (`traces/<tool>.md`): guards, defaults, parameter rules, layout.
- `how` says what the image must already hold for an edit to make sense. A route may have its own `requires` and `excludes`.

The first route of a case is built. A further writer route is tried once and dropped when it does not leave the form.

## 4. Field edits

**Exact places.** Offset and size are exact and come from a layout table or struct. One edit names one place in its base; "data block N, N at least 2" is no edit. A structure
that an allocator placed is named by a reference that the builder resolves read-only on the built base: `"structure": "xattr block named by i_file_acl of inode 13"`; offset and
size inside it stay exact, and the build log has the resolved number. The kinds of reference are a closed list in `rules.md`.

**Locators.** `catalog/<fs>/locators.tsv` (`structure size locator kind pointer`) has a row per structure that an edit reaches. An edit's `structure` starts with a locator's name
and adds the instance; offset plus size stay inside the locator's size. Lint checks both.

**Values** follow the notation in `rules.md` (integers with byte order, byte strings, fills). An edit of a structure written in the host's byte order says so.

**Compressed structures.** Offsets are into the bytes as stored, so the base stores the structure uncompressed (the writer's options are in its trace). Metadata in blocks that
each have a header is addressed as a stream: the contents without the headers; the builder splits an edit that crosses one. Compressing an edited block again
is no edit, since its size moves everything behind it. A structure that cannot be stored uncompressed is reached by a writer route only, or stays a candidate. An
uncompressed base tests only a reader's uncompressed path.

**`checksum`** is on every field edit: `recompute` (made right after the edit), `leave-stale` (no longer matches) or `none` (this base has none for it); the reason is in `how`. A
guard leaves no checksum wrong. Damage leaves what its cause leaves, which is nearly always a stale one.

## 5. Settings: `requires`, `excludes`, `variants`

A setting is fixed for the whole image when it is formatted or mounted, and two cases can want different values. An entry is one of:
- `{"option": "<tool>:<option>", "value": "<value>"}`, the key a row of `catalog/<fs>/keys.tsv` (`key tool kind pointer`; kind `option`, `env`, `config`);
- `{"mount": "<option>"}`;
- `{"case": "<ID>"}`, of the same format.

One token per entry, written as passed; a comma list becomes one entry per token, an argument is `name=value`. An environment variable is `<tool>:env` with `NAME=value`, a
configuration key `<file>:<key>`.

- `requires`: settings without which the form cannot arise, also when they are the tool's default. A plain read-write mount is none.
- `excludes`: settings with which it cannot arise; `*` means any value.
- They conflict when one key and name has two values, or `name` meets `^name`; `pack.py` keeps such cases apart. The lists that count are the route's (else the case's) plus those
  of its base.
- `variants`: values that must each appear in an image. `{"setting": "<key>", "values": [...]}`; `{"prose": "<what>", "values": [...]}` for something no option chooses;
  `{"see": "<what>", "values": ["... (<ID>)"]}` for forms that other cases build. `requires` never lists what `variants` varies.

## 6. `expected`: the answer

| Key | Of | Meaning |
|---|---|---|
| `result` | all | `reads-as-valid`; `error-on-access` (the volume opens, the subject gives an error); `refuses` (the volume does not open) |
| `basis` | all | the authority, in this order: `written` (we put it there), `defined` (the source that defines the format says it), `agreed` (several programs of different origin do). One program alone is a gap |
| `shows` | when `result` does not say it all | what a right reader exposes, in prose; times as stored |
| `fails` | broken | the smallest thing that fails; `none` when a right reader reads everything, as with a stale second copy |
| `still_reads` | broken | what still reads; `nothing` with the reason |
| `lenient_answer` | where a sound reader may do either; always for a checksum check | one sentence. The values of both answers are in the manifest's `expect` |
| `limit` | when the default does not fit | `{"seconds", "memory_mb"}`; the default is in fixture.md section 3 |

What a program does (warns, goes read-only, uses a second copy) is not an answer. Where the defining source and the reference reader differ, the source is right; the reader's
result stands in `readers.tsv`, `notes` name the difference, and `expect.tsv` corrects the listing. A reader whose defining source is silent about a form has no `defined` basis
there.

## 7. What readers and checkers did

`catalog/<fs>/readers.tsv` is written by `readers-table.py` from the observations, never by hand: `case image reader version origin role result shows seconds memory_mb run`.
- `origin`: `system` (a working system or its driver), `tool` (an outside program or library), `ours`, `under-test`. Only the first two count for case-rules D.
- `role`: `reader` lists or reads files, `checker` reports on structures. A checker counts as one of the two readers of a broken image when `shows` says what it found in the
  damaged structure; the other one must be a `reader`.
- `result` of a reader: `reads-as-valid`, `warn-continue` (reads, and logs an error about the form), `refuses`, `read-only-only`, `error-on-access`, `goes-read-only`,
  `uses-redundant-copy`, `hangs` (had not ended when the tool stopped it, twice, alone; or a list without end), `crashes`, `not-detected` (reads a broken image as if it were
  sound).
- `result` of a checker, from its verdict on one repair run and the listing before and after: `no-change` (clean; a log replayed or a line of advice does not count),
  `fix-no-loss`, `fix-discards-data` (something that the listing records changed or went), `report-only`, `abort` (stopped, or ended by the limit), `not-detected`.

A hang or a crash with the limit it ran into is a result like any other. A run that ends between the case's limit and the tool's stop keeps its result and `seconds`; it has missed
the limit. The verdict and the listing decide, not a comparison of the image: `e2fsck` rewrites the superblock in every repair run. A repair that drops a log with changes to
replay loses data. A limit of the host's interface (the buffer of `getxattr`) is no refusal by the reader. Free counts and other derived values, and state that holds nothing, are
no loss; a lost name or a changed date is. A warning that a volume was not unmounted counts for a case about that state only. Which exit codes mean clean, repaired, left or
stopped is in `rules.md`.

## 8. Writers and their roles

`writers` in `sources.json`, keys `writer option role era pointer` and optionally `via`, `paths`, `until`: one entry per writer, plus one for an option that needs an older writer.

| Role | What it is |
|---|---|
| `reference-writer` | the format's own driver and official tools, and earlier drivers of the same format |
| `common-writer` | another writer whose disks a reader meets (another system's driver, an independent formatter) |
| `reference-reader` | the reader by which the format is judged: its own driver, or the kernel's for a read-only format |
| `foreign-creator` | a tool that makes a form which a reference writer then keeps up |

A debugging tool (`debugfs`, `xfs_db`) or a byte editor is never a writer; it is a way to build. An open copy of a closed format's driver is a pointer, never the authority. Every
writer is pinned and traced. For closed writers the work is best effort: find the cases, build the images, observe.

## 9. Candidates, gaps, areas and names

| File in `catalog/<fs>/` | Columns | What it is |
|---|---|---|
| `candidates.tsv` | `key state class form mistake pointer reason old into` | every form without an image of its own. `state`: `open` (not judged, or no class can be named), `wanted` (judged, no record yet), `cannot-build` (with what is missing), `removed` (was a case, or is the same as another one; `old` and `reason` are kept, `into` names the case that has the mistake). `key` is words, never a case name |
| `not-covered.md` | | the candidates as text for a person, written by `candidates.py report`; never edited |
| `gaps.tsv` | `id field note` | fields that a record should have and does not, `image` for a case whose disk is not built, `split` for a broken one that still has several. A set is finished when it is empty |
| `areas.tsv` | `area old structure` | the area words, the older words they replace, separated by commas (`INV-SUPERBLOCK` for that of the rules), and the structure each is about |
| `names.tsv` | `old number new old_image new_image reason` | the names before the renaming, a row per old case and image; `number` is the place of the broken image in the old record, counted from 0, empty for a whole case; `new` is `-` for a removed one; `old` is empty in the row of an image alone. It translates the folder names inside the images |
| `ledger.jsonl`, `writer-recipes.jsonl` | | changes over the versions (corpus-discover 3); operations of writers (section 1) |
| `causes.md` | | the states that known causes leave, a table with the key in backticks in its first column (model in rules-template.md) |

## 10. The variation table

`catalog/<fs>/variation.tsv`, columns `object dimension class kind basis ids`, asks whether the list of candidates is complete. `kind` is `case`, `candidate` or `n/a`; `ids` holds
case names and candidate keys.

- One section per object that a reader resolves; its first rows (`members`) name its structs, and every struct belongs to one object.
- Every object has rows for each dimension: its classes, or one `n/a` row with a reason ("not considered" is none).
- One class per dimension starts with `typical:`. Both sides of a boundary (the representation changes, a width or limit is reached, the reader branches) get a class. Classes add
  up, they do not multiply: a pair is a class only where one dimension changes the other's limit.
- `basis` is a pointer or a writer. A class without an ID becomes a candidate.

| Dimension | What varies |
|---|---|
| `length-count` | 0, 1, typical, the maximum; where a value spills into another block or form |
| `encoding-case` | character set, invalid bytes, case and normalisation, code pages |
| `representation` | the same data stored another way: linear, hashed, inline; device geometry that moves it |
| `nesting-depth` | tree depth 1, 2 and the maximum; chains of parents |
| `ordering` | sorted and unsorted, out-of-order log records, a ring that wraps |
| `holes-sparse` | holes at the start, middle and end, all hole, unwritten |
| `version-feature` | each feature or version that changes the layout, on and off; pairs that share a field |
| `redundancy` | copies that agree, differ, or one bad copy |
| `damage-interrupted` | the states of `causes.md`, and the guards and checks |
