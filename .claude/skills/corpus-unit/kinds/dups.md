# Kind: dups

Implements the duplicate decision of corpus-discover step 3 ("Two passes, sliced differently", the paragraph on `find-dups.py`).
One produce unit per area (or per group of features). It decides which stubs describe the same on-disk form, so the union holds
each form once and recall can be counted. Common rules: corpus-unit.

**Brief supplies:** the area or features it owns, the union folder, the pair file, and whether it covers one pass or two (after the
pilot, one pass: there are no only-pass-2 stubs, and only text matches inside the area are decided).

**Read (by heading or line range; the driver builds no packet for this unit):** record-format section 8 (placement); `rules.md` section 0 (features), 1 (what decides validity) and 6 (granularity: one stub per on-disk form class that changes how a reader interprets
the structure).

## Inputs (all under `.corpus-work/<fs>/union/` unless the brief says otherwise)

- `<area>.jsonl`: stubs with final IDs (`id feature area scenario anchors pointers kind mistake`).
- `<area>.tsv`: `status p1 p2 id feature scenario`, status `matched`, `only-pass-1` or `only-pass-2`.
- `dups.tsv`: candidate pairs (`id_a id_b signals text_ratio shared_pointers text_a text_b`).
- Your stubs are those of the features this unit names. Filter by script; read only them. A pair across two areas is decided by the
  unit of the first stub's area.

## Method

1. Every candidate pair with at least one of your stubs: `merged into <ID>` (same form; keep the clearer stub, preferring the
   pass-1 one) or `keep-apart` (different forms: two sides of a threshold, one variant against another where the form differs).
2. Then, by meaning, every `only-pass-2` stub of yours against your `only-pass-1` stubs. Sort by feature and anchor first (script),
   then judge.
3. Two stubs are the same form when a fixture holding one holds the other. A stub naming a different writer of the same on-disk
   form is the same form: keep one, name both writers in its scenario.
   A case and a rule are one state when the case's image is the rule's broken image. Record-format section 8 says which of the two it is;
   that one survives, whichever pass it is from, with its own ID, kind and `mistake`, and the other is `merged into` it.
4. The survivor (the pass-1 stub where a pair of one kind spans both passes) keeps its ID and gets the union of both stubs' anchors and
   pointers, a `mistake` and, where useful, a scenario covering both wordings. The merged-away stub's ID stays unused until `renumber.py`.

## Output (your folder)

- `decisions.tsv`: header `a<TAB>b<TAB>decision`, one row per pair decided, both kinds (candidate pairs and meaning pairs):
  `merged into EX-DIR-004` or `keep-apart`.
- `merged.jsonl`: your stubs after the merges, order by ID, one line per surviving stub (the input of `assemble-stubs.py`).
- `recall.tsv`: header `feature<TAB>matched<TAB>only_pass_1<TAB>only_pass_2`, counted after your decisions (a pass-2 stub merged
  into a pass-1 stub counts as matched). These counts are the recall measure the orchestrator reports per area.

## Before you finish

Script check: every candidate pair of your stubs is decided; `merged.jsonl` has one line per surviving stub; counts add up
(stubs before = after + merged away; matched + only-1 + only-2 = stubs after).

**Gates:** that script check; `find-dups.py --decisions` later accepts the decisions file. **Summary counts:** pairs decided by
decision, stubs before and after, recall per feature.
