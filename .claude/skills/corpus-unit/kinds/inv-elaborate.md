# Kind: inv-elaborate

Produce unit, corpus-invariants step 3 ("Elaborate"): turn 10-15 invariant stubs into full invariant records, each checked against
the reader and checker traces as corpus-discover step 4b says for cases. Common rules: corpus-unit, SKILL.md.

## The brief supplies
- the area; the output folder; the gates if different from the step's; a fix or rework unit also has `given.jsonl`,
  `fix-list.txt`, `errors.tsv` (kind `fix` covers that)
- the stubs are in the driver line's `records` file (`scenario` holds the rule)

## The packet supplies
`packet/context.md`: record-format sections 3, 4, 5, 6, 7, 8 and the rules.md sections on verdict mapping, reference kinds and
granularity, plus the trace sections the records cite or the area matches. `packet-<n>.md`: your stubs with anchor rows and source
excerpts. Read both in the first turn. Locators, keys and cases: `rg` for the rows you need.

## Write one record per stub (record-format section 3)
Keep the stub's `id`, `area`, `anchors` (not its `feature`: the lint refuses that field in a rule), and its `pointers` with one exception: a pointer `check-citations.py --sites`
reports moves to the check site (the line it names, or for a definition the `if` inside it). A pointer you add is in a form `check-citations.py` accepts
(record-format section 2, `pointers`): never an invariant-list key copied as is (a key names a list row; cite the source line or the spec
section it came from). Then:
- `rule`: what valid images obey; every form a writer produces stays inside it. An exception stays only when it names the
  writer-made case that would otherwise fall outside.
- `break`: one element, or a list of elements that are different broken states, each naming in `exercises` the `expected` entries
  it exercises. Structure from the locators: the text starts with a `locators.tsv` name, exactly as spelled there
  (`<name> of <which one>`, never a description such as "extent record 0 of ..."; an allocator-placed structure by a reference
  kind of the rules file); offsets and
  sizes exact from the struct-field and layout anchors; `base` a case in which the edited structure exists (and is stored in a
  form the edit can address: name the options in `requires` of that route); `checksum` always `recompute`, `leave-stale` or `none`.
- `also_breaks`: the other invariants the edit breaks, per break element. Recompute every stored value the edit leaves stale
  (other copies, counts, sizes, derived flags, checksums) and ask of every other rule of the area whether it still holds. A rule no
  single edit can isolate keeps `also_breaks` and says why in `notes`.
- `expected.reader`, and `expected.checker` where the format has a checker, in the words of record-format section 7, branch by
  branch from the trace sections, per path (`read`, `write`, `mount`) where they differ; `unobserved` where the traces cannot
  settle it, never guessed. A reader that misses the break is `not-detected`; a checker that ends clean is `not-detected`.
- `reader_parameters`: mount options or settings that change the outcome. `notes`: where other readers or tools differ.
- A stub that is the same rule as another: `"status": "retired"`, `"retired_reason": "duplicate"`, `"moved_to": "<ID kept>"`. A
  stub that is a valid form a reader handles: `retired_reason: moved-to-case`, `moved_to` the case ID (name a missing case as a
  lead). A retired case that states your rule: name it in `notes` as `(moved from <ID>)`.
- Links (`also_breaks`, `interacts_with`) only to IDs in `invariants.jsonl` or `cases.jsonl`; `ref:<area>/<rule>` for another
  area's rule not yet numbered.

## Check while writing
What a careless reader returns on this very image (the stub's `mistake`, kept as the first sentence of `notes`, "Mistake: ..."), and that it differs from the
right answer (kind `elaborate`, first check). Edit offsets against the base layout (stream or table position at the stated options); every derived value the edit leaves stale
named; every number recomputed and the worked values in `log.md`; `expected` per branch, with the `if` each trace test sits in;
- the rule against each variant its cases cover (older and newer format versions, each feature set or clear, one block and several,
  a continued structure): a variant a writer makes that breaks the rule narrows the rule or becomes its named exception;
- `expected` walked from the start, not from the targeted check: for the reader from mount or open, for the checker from its first
  phase, name each gate, verifier or recount that meets the edited bytes first; the first one that acts decides the verdict;
- every offset, size and byte order from the anchor row or the source line, never from memory; a structure written in the host's
  byte order says so in the edit;
no template placeholder; bytes and characters counted one by one.

## Output
`out.jsonl` (records, sorted by ID), `results.tsv` (`ID<TAB>ok|fixed|unbuildable|retired: <why>`, one line per stub given), `log.md`.

## Gates
The step's: normally `results-check.py <out>`, `lint-catalog.py <out> --kind invariants --catalog <catalog>` and `check-citations.py <out> --sources
<sources.json> --sites` (each code pointer names the check site on one line: the `if` or the error call, never a definition,
brace, comment or the middle of another statement). Fix what they report. Also read the lessons file for this kind (corpus-unit, SKILL.md): it lists what
re-reviews found most often.

## Summary-line counts
records by reader action, retired, `unobserved` entries, leads.
