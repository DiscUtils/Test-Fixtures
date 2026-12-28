# Kind: fix

Fix unit: a rework made by the driver after a whole re-review found errors, or a fix unit added with `--fix-list` (an audit
fix, a lint fix, a migration fix). Never a redo (conventions section 0, "Review rounds", "Fix units, never redos"). Common rules:
corpus-unit, SKILL.md. Sonnet.

## Find your inputs
The driver's JSON line in your prompt gives: `folder` (yours), `step`, `before` (= `given.jsonl`: the listed records as merged, and every base they start from),
`fix_list` (= `fix-list.txt`: the IDs you may change; a `+<ID>` line allows a new record with that ID), `errors` (= `errors.tsv`,
`ID<TAB>what the re-review found wrong`; a hand-added fix has the reason in its brief), `brief_was` (the brief of the step's root
unit: its `kind:` line names the kind file of the method that wrote the records, and it gives the area), `brief` (a hand-added
fix's own brief, naming what is being fixed; a rework made by the driver has none: this file is its brief), `packets` when the
step has one. Read `given.jsonl`, `fix-list.txt`, `errors.tsv`, `brief_was` and the packet in the first turn. The method that wrote
the records is the kind file named by `brief_was`: its "Check while writing" and format sections apply to what you correct.
Traces: read only the sections an error needs.

## What to do
For each line of `errors.tsv`:
1. Check the finding against the trace and the sources first. If it holds, correct the record in full: every field the error
   touches (`variants`, edit values, `expected`, `checksum`, numbers, pointers, links), and every derived value that changes with
   it. If it does not hold, keep the record as given and log `NOTWRONG <ID> <reason> <source>:<path>:<line>`.
2. Search `given.jsonl` for the same mistake in the other records of the list and fix those too. The same mistake in a record
   outside the list is not yours to fix: name its ID in your summary.
3. A record that cannot be made right is retired with a reason, never dropped. A question the rules do not answer goes in the
   record's `notes` and your summary, not a ruling.

## Output (your folder)
`out.jsonl`: every record of `given.jsonl`, in its order, with the records of `fix-list.txt` corrected and every other record byte
for byte as given; a new record (`+<ID>` in the list) is appended in sorted position with that ID, written without the `+`
(the `+` is list notation only, and lint accepts only final IDs). `log.md`: `READ` lines, one `FIXED <ID> <what>` or `NOTWRONG ...` line per
error, `RECORDS <n>`.

## Gates
The step's, normally `lint-catalog.py <out> --kind <cases|invariants|ledger> --catalog <catalog>`, `check-citations.py <out>
--sources <sources.json>`, and `check-fix-scope.py` as its `--help` says for your folder. The driver runs the scope check again on
`done` and fails the unit on a change outside the list.

## Summary-line counts
errors fixed, errors rejected, other listed records fixed for the same mistake, IDs outside the list that need it.
