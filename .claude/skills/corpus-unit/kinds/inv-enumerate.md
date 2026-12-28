# Kind: inv-enumerate

Produce unit, corpus-invariants step 2 ("Enumerate"): stubs of invariants, one pass of two. Common rules (packets, few turns,
citations, log lines, reply line, `DONE`): corpus-unit, SKILL.md.

## The brief supplies
- the area and its features (rules.md section 0), the pass (`P1` or `P2`), the output folder
- pass 1, by list item: the list files to walk (`.corpus-work/<fs>/lists/invariant/*.tsv`, plus the on-disk lists the area
  touches) and the source files whose rows are yours
- pass 2, by structure: the structures of the area (from the on-disk lists, the locators, the cases)
- the leads file `.corpus-work/<fs>/invariants/leads/<area>.md` (read whole: each lead about a broken or out-of-limit stored form
  is a rule)
- the sources and tags (run-facts.md)
Read, by heading: corpus-invariants "Record behaviour, not a policy", "Where the rules come from", "The record"; record-format
sections 3 and 8; rules.md sections 0, 6, 7. No packet: filter lists and records with `rg` or a script, never read a list whole.

## What a stub is
One JSON line: `{"id": "<P1|P2>-<n>", "feature": "<FS>-<AREA>", "area": "<area>", "scenario": "<the rule, as valid images obey it,
and its break, one line>", "anchors": ["<list key item|group|value>", ...], "pointers": ["<source>:<path>:<line> <symbol>"],
"kind": "invariant", "mistake": "<what a reader does wrong and returns, kind `enumerate`>"}`. Nothing else; a rule without a nameable mistake is no stub:
its rows go to `rows.tsv` as `not-relevant: no mistake`. IDs are provisional (`P1-1`, `P1-2`, ...); `union.py` allocates the real ones.

## Method
- **One rule, one stub.** Count rules, not check sites: two sites testing the same rule are one stub with both keys. A
  stub that is the conjunction of two rules is split.
- **A form a writer produces, or that the reader handles as valid, is a case, not an invariant**: no stub; name it in the summary.
- **Skip memory, I/O and thread failures**: not stored bytes, so not invariants.
- The catalog already holds invariant stubs from discovery (`catalog/<fs>/invariants.jsonl`; read your features by script). A rule
  one of them states gets no stub; name its ID in the summary. `cases.jsonl` tells which forms are valid.
- Kinds of rule to cover: checksums; bounds (a field inside its limit, an offset inside the image or table); counts agreeing with
  entries present; references resolving to an object of the right type; sizes against block and limit; order; tree shape (no
  loops, parent of the root); redundant copies agreeing and one copy bad; reserved and unused fields (one rule per field group);
  magic and version values; the decompressor's own checks. Which of these the format has: run-facts.md.
- A rule another area owns: no stub, name it in the summary.
- Pass 1: go through each row of your lists at its `ref`, read the check, write the rule it enforces; `anchors` holds the list
  keys. Then the leads: each gets the keys of the check that catches it, if any.
- Pass 2: go through each structure of the area, field by field, asking which rule a damaged value breaks; use the layout and
  struct-field rows for the fields. You do not see the other pass.
- Reader and checker behaviour is not written here (step 3 does).

## Output
In your unit folder (`.corpus-work/<fs>/invariants/enumerate-<pass>/<area>/`): `out.jsonl` (new stubs, sorted by id); pass 1 also
`rows.tsv` (`key<TAB>what`) for every list row no stub names in `anchors`: the
existing invariant ID that states its rule, `other-area:<area>`, `memory`, or `not-relevant: <reason>`; `log.md` with a `READ`
line per list, record file and source file.

## Before finishing
- Completeness: is every list row of your files either in a stub's `anchors` or a memory/I-O/thread failure? Add what is missing.
- For each object of the area (rules.md section 6): could a damaged image break a rule no stub or existing invariant names? Each
  yes is a new stub.
- Gates: `apply-pass-review.py --check <out>`; pass 1 also `inv-rows-check.py --dir <your folder> <your list files>` (every row in a stub's `anchors` or `rows.tsv`); run it
  yourself before finishing. Pass 2: only the first.

## Summary-line counts
stubs by feature; existing invariants named; (pass 1) list keys covered and not relevant; rules skipped as another area's; cases
noted.
