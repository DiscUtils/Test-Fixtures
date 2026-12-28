# Kind: inv-map

Produce unit, corpus-invariants step 4 ("Map"): map each key of one invariant list to the invariant it enforces, or to a reason.
Run after `unmapped-anchors.py --fs <fs> --lists-dir .corpus-work/<fs>/lists/invariant` reported the keys without a map row. Common
rules: corpus-unit, SKILL.md.

## The brief supplies
`keys.txt` in your folder: the unmapped keys, `<list><TAB><key>` where a key is `item|group|value` of the named list; the sources
(run-facts.md) to read a site at its `ref`. A packet is not used.

## Method, per key
1. Read the list row (`ref`, `how`) and, where the row does not settle it, the site in the source.
2. Find the invariant whose rule that test enforces: `rg -i` the item name and the structure in `catalog/<fs>/invariants.jsonl`,
   capped (`| head -20`). Invariant IDs only, never case IDs; only live and hypothesis records, never `retired`. Many keys share
   an invariant: a field of plain data maps to its structure's rule; the same check in another source tree (reader, tools, other
   implementation) maps to the same invariant.
3. No record fits and the test is on stored bytes: write the row with `cases` `K-<unit>-<n>` and add a stub to `out.jsonl`:
   `{"id": "K-<unit>-<n>", "feature": "<FS>-<AREA>", "area": "<area>", "kind": "invariant", "scenario": "<the rule, one line>",
   "anchors": ["<the key>"], "pointers": ["<source>:<path>:<line> <symbol>"], "mistake": "..."}` (`mistake`: kind `enumerate`; none to name: `not-relevant: no mistake`). `K-<unit>-<n>` is provisional: the orchestrator
   numbers the stubs with `number-stubs.py` (final `<FS>-INV-<AREA>-<NNN>`) and replaces the keys in `out.tsv` from its `ids.tsv`;
   corpus-invariants step 3 elaborates them. One stub per rule, shared by the keys that test it.
4. The key cannot be on disk or cannot change what a reader sees (in-memory state, an allocation or I/O failure, a cache, a caller
   argument, a log-only message): `cases` is the word `not-relevant`, with `not_relevant_reason` filled.
5. A checker message with no mapped rule but a real stored-bytes cause: step 3, not step 4.

## Output
- `out.tsv`: header `list<TAB>key<TAB>cases<TAB>not_relevant_reason`, one row per key of `keys.txt`, keys copied exactly; `cases`
  comma-separated IDs or `not-relevant`.
- `out.jsonl`: the `K-` stubs (empty if none). Log `RECORDS <rows>`.

## Before finishing
Every key of `keys.txt` has exactly one row; every ID written exists (`rg -c '"id": "<ID>"'` capped); every `not-relevant` has a
reason; every `K-` ID used in `out.tsv` has a stub. Gates: none unless the brief names them.

## Summary-line counts
keys mapped, not relevant, new stubs.
