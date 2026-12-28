# Kind: inv-dups

Produce unit, corpus-invariants step 2 ("Union"), which works as corpus-discover step 3: decide the duplicate candidates of one
area's union and find the ones the script missed. The two enumeration passes were written independently, so most duplicates share
no anchor key. Common rules: corpus-unit, SKILL.md.

## The brief supplies
- the area (its feature, `<FS>-INV-<AREA>` or the one the union uses)
- the union folder: `union.jsonl` (stubs with final IDs `<FS>-INV-<AREA>-<NNN>`; fields `id feature area scenario anchors
  pointers kind mistake`), `union.tsv` (`status p1 p2 id feature scenario`: `matched`, `only-pass-1`, `only-pass-2`), and `dups.tsv`
  (candidate pairs: `id_a id_b signals text_ratio shared_pointers text_a text_b`)
Read only your area's lines (filter by script or `rg`). Read sources only when two rules cannot be told apart from their text and
pointers.

## Method
1. Every candidate pair of `dups.tsv` with at least one stub of your area: `merged into <ID>` (the same rule; keep the clearer
   stub, the pass-1 one where the pair spans both passes) or `keep-apart`.
2. Then, by meaning, every `only-pass-2` stub of yours against your `only-pass-1` stubs (and, where the format seeded discovery's
   invariant stubs, against those too): same rule or not. Sort by structure and anchor with a script first, then judge.
3. Two stubs are duplicates when they state the same rule: the same field or structure, the same bound or agreement. A stub whose
   rule is the conjunction of two others is kept apart from them. Different sides of a threshold, or different structure
   variants, are different rules. A stub naming a different writer or reader of the same rule is the same rule (keep one, mention
   both in its scenario).
4. A rule whose broken image a live case of `cases.jsonl` already is, is one state with it: record-format section 8 says which it is. The case:
   `merged into <case ID>`, and the rule is left out. The rule: it stays, and `case-leads.tsv` gets `case ID<TAB>rule ID` (a fix unit retires the case). A rule of another area is not yours: name it in `out.md`.

## Output (your folder)
- `decisions.tsv`: header `a<TAB>b<TAB>decision`, one row per candidate pair and per extra pair you found; decision is
  `merged into <ID>` or `keep-apart`.
- `merged.jsonl`: every stub of your area after merging, sorted by id, same lines as `out.jsonl`. The survivor keeps its ID and
  takes the union of both stubs' anchors and pointers and, where useful, a scenario covering both wordings; the merged-away stub
  is left out.
- `recall.tsv`: header `feature matched only_pass_1 only_pass_2`, counted after your decisions (a pass-2 stub merged into a
  pass-1 stub counts as matched).
- `out.md`: pairs decided, merged, kept apart, extra found, stubs before and after.

## Before finishing
Every candidate pair of your area has a row; `merged.jsonl` has one line per surviving stub; the counts add up (a script check).
No stub appears in `merged.jsonl` that a `merged into` row removed.

## Summary-line counts
pairs decided by decision, stubs before and after, recall per feature.
