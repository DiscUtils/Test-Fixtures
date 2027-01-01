# Kind: map (step 3)

Every key of the on-disk and checks lists points at a case, a candidate or a reason. One unit per list with keys left, or per slice of one. No packet.

**Brief supplies:** `keys.txt` (`list key`, from `unmapped-anchors.py`) and the unit's slug. **Inputs:** the list rows by `key`; `map.tsv`, whose rows show how earlier keys went;
`cases.jsonl` and `candidates.tsv`, by search on field names and words, never whole.

## Method, per key
- Plain data maps to the case or candidate that reads or writes the field; an enum value on which no reader branches, to the one of its enum; the same field or check in another
  tree, to the same row as in the primary tree.
- A check maps to the form that it catches. Read the site at its `ref` when the row does not settle it. Many places that test one rule share one candidate.
- Nothing fits, and the key names something on disk that a reader can get wrong: a candidate line in `stubs.jsonl` (fields as in [enumerate.md](enumerate.md), `"kind": "candidate"`, ids `K-<unit>-<n>`), one per mistake, shared
  by its keys.
- Else `not-relevant` with a reason: "not present at <tag>", padding, only another format's, memory or I/O failure, a caller's argument, a message only, no mistake to name.

## Output
`out.tsv` (`list key cases not_relevant_reason`): one row per given key, copied exactly; `cases` holds case names, candidate keys or `K-` ids, with commas, or `not-relevant`.
`number-stubs.py keys` puts the keys where the `K-` ids stand, then `merge-map.py` adds the rows to `map.tsv`. `stubs.jsonl`, `log.md`.

**Check by script:** each given key has exactly one row; each name exists; each `not-relevant` has a reason; each `K-` id has its line. **Gates:** none.
**Counts:** keys mapped, not relevant, new candidates.
