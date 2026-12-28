# Kind: elaborate

Implements corpus-discover step 4, "Elaborate against the traces". One produce unit per 10 to 15 stubs of one area: it fills the
full case record for each stub, checking it against the traces while writing. Common rules: corpus-unit. The gates fail without `results.tsv`, one line per stub given ("Output", below).

**Brief supplies:** the stub IDs (or the chunk file), the area, and anything specific to the unit (a base another unit changed).

**Packet:** your stubs with their anchor rows and source excerpts; record-format sections 2, 4, 5, 6, 7, 8; the `rules.md` sections
named in `run-plan.json` (normally 2, 3, 4, 5, 7); the trace sections your records name and those of the area. Read all packet
files in your first turn.

## Write one record per stub

Keep the stub's `id`, `feature`, `area` and the form its `scenario` names. The record has no field for the stub's `mistake`: write it as the first
sentence of `notes`, "Mistake: ...", corrected where the traces show another. Fill the fields of record-format section 2:
`scenario`, `status`, `confidence` (`sourced` or `hypothesis`; a scenario with no source is still recorded), `build`, `requires` /
`excludes`, `variants`, `files`, `device`, `reader_parameters`, `lookup`, `expected`, `applies_to`, `interacts_with` (IDs in your
packet or in the catalog only; see "References between areas" below), `supersedes` / `superseded_by`, `pointers`, `notes`. You add no IDs. Most important:

- **`build`**: the writer route and options and era, or a field edit on a named base with exact offsets from the anchor rows (or a
  reference kind and its locator), and `checksum` always. Every route reaches the form in `scenario`. Each option is one that writer
  takes in the route's era (sibling tools parse their own option sets). An input the writer reads (a file list, an added xattr)
  goes through the writer's own filters: check in its trace which inputs reach the image. Every value the record states about the
  image comes from that writer's trace and defaults, never from a sibling writer's rule. A form no tool makes is a field-edit build
  (`reader-only`), or an invariant (record-format section 8). The lint holds these exactly, never words: the base is a case ID or
  `fresh image`; an edited structure is a name from `locators.tsv` with a reference kind from `rules.md`; every edit has a byte
  offset (also into text or packed metadata); every `interacts_with` link is mirrored on the other record and names a case, never an invariant (a case's tie
  to a rule is said in its `notes`; `requires` holds settings, not IDs).
- **`requires` / `variants`**: option keys of `keys.tsv` only; settings only; a varied setting goes in `variants`, never pinned in
  `requires`.
- **`expected`**: what the reader traces say the reference reader and checker do, in the words of record-format section 7 (never
  `not-detected` in a case), or `unobserved`.
- **Past forms**: a form no writer in `writers` still produces at its latest release: the past and current forms linked by
  `supersedes` / `superseded_by`, the past one with an `older:` era.
- **Version-dependent items** (changed default, removed option, migration): one line per case to `ledger-candidates.jsonl` in your
  folder: `{"case": "<ID>", "what": "<what changed, and when>", "pointers": [...]}`.
- **A stub that is not a live case:** same form as another stub of yours: write it with `"status": "retired"`, `"retired_reason":
  "duplicate"`, `"moved_to": "<survivor>"`. Not an on-disk form: `out-of-scope`, note "recipe: <what>". Wrong: `wrong` and why.
  A case stub that is a rule, not a form: leave it out of `out.jsonl` and list it in `invariant-leads.md`
  (`<case ID><TAB><rule><TAB><mistake>`); `case-to-rule.py` retires it.
  Stubs of `kind: invariant` (`<FS>-INV-...` IDs) are not in your chunk: they are seeded into `invariants.jsonl` and elaborated by
  corpus-invariants (inv-elaborate).
- A scenario you find with no stub is a lead in your summary, not a new ID.
- **References between areas.** A topic another area owns gets no stub from you. Where a record points at a case in another area
  (`interacts_with`, `requires`, `also_breaks`), write `ref:<area>/<short description>` as a whole list element, never a guessed ID
  and never inside prose; the driver turns each placeholder into an xref unit, and `merge.py` replaces them. If that area has no
  IDs yet (the other areas during the pilot), write the topic in the record's `notes` as `(cross-area <area>: <description>)`
  instead; a fix unit resolves those once the area is numbered (corpus-discover, "References between areas").

## Check while writing (before `DONE`, per record, against the trace sections)

- the mistake on this very image: work out what the careless reader of `Mistake:` returns from the bytes this build leaves, and what a right one
  returns. The same: change the build (other content, size, order or neighbour) until they differ, or say in `results.tsv` why it cannot. Ask the same of the
  base disk: zeros where stale bytes should be, a second copy that agrees, a default equal to the edited value or a single file can hide it;
- every device of the image is in `device`, with its size and role, and the volume's size is stated, or called free when any will do. A claim of where something lies (which group,
  chunk, device or block) is worked out from the allocator's trace, or is a setting the build checks;
- every step of every route, parent and base creation steps and prose steps too: each guard, default and parameter rule holds for
  this record's options, `requires`, `variants` and the defaults they pull in; the result is the named form, not a neighbour;
- field edit: the layout after the edits, starting from the base layout, against every layout rule of the format (overlap,
  alignment, bounds, file length, checksums to recompute). Every edit names its exact target (block, offset); a range or prose
  target fails;
- every number the record states (also in `how`, `notes`, `also_breaks`) against the base layout and defaults, and every value left
  open against the layout rules' bounds;
- `expected` follows branch by branch from the reader traces for the image this build makes, walked from mount or open (the checker:
  from its first phase) through every gate, verifier and recount before the one the case is about; what they cannot settle is `unobserved`;
- a route that uses the driver as writer: what it writes at run time (conversions and their thresholds, preallocation, what is logged,
  what a sync or a forced stop leaves in place, knobs and build options) comes from a writer trace of the driver or a source line you
  read. With neither, say so as a `QUESTION:` line; never assert it.

Write the worked numbers of every route (blocks, what a split leaves, a size at a threshold) in `log.md` for the re-review.
Never conclude that no writer makes a form because the traces do not show one: a path not traced is `unobserved`.

**Generic findings of earlier re-reviews, check them yourself:** an `expected` or effect stated as settled where the deciding code
was not read (your notes say "not read": the field says `unobserved`); `variants` values that differ from the bytes the edit writes;
a miscounted quantity (for example names, padding, entry or slot counts, block counts: count in `log.md` item by item); an edit
that sets some fields of a group and leaves the rest; a value set that collides on another writer's route (for example a name
set); a placeholder left in the text. The run's `lessons/elaborate.md` lists the ones this format shows.

## Output and gates

`out.jsonl` (records sorted by ID), `results.tsv` (`ID<TAB>ok|fixed|unbuildable|retired|rule: <why>`, one line per stub given; `rule`: left out, in `invariant-leads.md`), `log.md`, `ledger-candidates.jsonl`,
`invariant-leads.md`. **Gates:** `python tools/corpus/common/results-check.py <out>`, `python tools/corpus/common/lint-catalog.py <out> --kind cases --catalog catalog/<fs>` and
`python tools/corpus/common/check-citations.py <out> --sources catalog/<fs>/sources.json`. A lint report of a link to a stub ID not
yet in the catalog is expected: list it, do not remove the link. **Summary counts:** records by status and confidence, retired,
leads.
