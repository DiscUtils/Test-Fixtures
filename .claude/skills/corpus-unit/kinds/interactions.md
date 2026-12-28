# Kind: interactions

Implements corpus-discover step 6, "Interactions". One produce unit per shared resource: a field, a fixed-size area or a pointer
that more than one feature touches (found from the struct-field anchors). Common rules: corpus-unit.

**Brief supplies:** the resource, its slug, and the features known to touch it.

**Read (by heading or line range; the driver builds no packet for this unit):** record-format sections 2 and 8 (by heading); `rules.md` sections 0, 6, 7; the catalog `cases.jsonl` and
`invariants.jsonl` (search by field name and by feature, skipping `"status": "retired"`); traces by heading; the struct rows of the
on-disk lists. Do not edit `catalog/`.

## Method

A feature that applies to several kinds of object is one set of cases with `applies_to`. A separate interaction case exists only
when combining two features changes the on-disk form or the logic to read it. For each pair (or set) of features that meet on your
resource ask: does some combination change the form or how a reader reads it (the reader branches on both; one feature's value
constrains the other's; a writer resolves an overlap one way)?

- It does, and a record already holds the combination: list it in `interactions.tsv`.
- It does, and no record holds it: write a stub (below).
- It does not: `no-interaction` with the reason.

Stub, in `stubs.jsonl`: `{"id": "I-<resource>-<n>", "feature", "area", "scenario": "<the combined form>", "anchors": [...],
"pointers": [...], "kind": "case|invariant", "mistake": "...", "interacts_with": ["<IDs of the single-feature records>"]}`. `mistake` (kind `enumerate`) is what a reader
that gets each part right alone still gets wrong in the pair; without one it is `no-interaction`. The orchestrator numbers
the stubs and elaborates them like step 4's. Name any other shared resource you find in your summary.

`interactions.tsv`: header `resource<TAB>features<TAB>ids<TAB>verdict`, one line per combination judged; verdict `held`,
`new-stub I-<resource>-<n>` or `no-interaction: <why>`.

## Before you finish

Every combination of features that share the resource has a line; every `new-stub` verdict has its stub and the stub names the
records in `interacts_with`.

**Output:** `interactions.tsv`, `stubs.jsonl` (empty when none), `log.md` (`READ` lines; `RECORDS <n>` = lines of `stubs.jsonl`).
**Gates:** none. **Summary counts:** combinations judged, held, new stubs, other shared resources.
