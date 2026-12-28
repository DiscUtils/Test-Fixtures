# Kind: rule-classes

Implements the reader test of corpus-invariants ("Which rules stay"), on merged rule stubs before `assemble-stubs.py` puts them into the
catalog. One produce unit per area. Common rules: corpus-unit.

**Brief supplies:** the area, the folders whose `merged.jsonl` holds the stubs (`dups/<unit>`) or a leads file (`case ID<TAB>rule<TAB>mistake`, case stubs that are rules: `id` is then the case ID), and for a second look the `classes.tsv` to look at.

**Read (by heading; no packet):** corpus-invariants, "Which rules stay: the reader test" (the classes and their tests); record-format section 8;
`rules.md` sections 1 and 7; the area's rules already in `catalog/<fs>/invariants.jsonl` (by script); a reader trace by heading where one line does not decide.

## Method

Take every stub of `kind: invariant`, or every lead. Think of a program that opens the image read-only, lists the tree and returns file data, and does not
notice the break: what does it return?

- Name the class. `reads-wrong`, `unsafe` and `gate` stay. Of `write-only` one rule per structure stays and of `no-effect` one per structure
  family, the plainest; count those already in the catalog. `same-mistake` goes, and names the rule that catches it.
- That the reference driver refuses the volume is no reason to keep a rule; that it notices nothing is no reason to prune one.
- A `mistake` that only says how one program behaves does not count: the rule goes, unless its defining source or unrelated programs agree
  (kind `enumerate`, `mistake`).
- In doubt the rule stays.

**A second look** (another unit): read only the rows marked `prune` and write a `classes.tsv` with the ones a reader can get wrong after all, as `keep`.

## Output (your folder)

`classes.tsv`: header `id<TAB>class<TAB>verdict<TAB>why<TAB>kept_instead`, `verdict` `keep` or `prune`, one row per rule stub or lead, one short reason each;
`kept_instead` the ID of the rule that stays, for `same-mistake`, `write-only` and `no-effect`. Change no stub: `assemble-stubs.py --classes` leaves
the pruned ones out and writes them to `catalog/<fs>/pruned.tsv`; `case-to-rule.py --classes` does the leads.

**Before you finish:** every rule stub has one row; no `kept_instead` names a pruned rule. **Gates:** none (`assemble-stubs.py` refuses a rule without a class).
**Summary counts:** stubs per class, kept, pruned.
