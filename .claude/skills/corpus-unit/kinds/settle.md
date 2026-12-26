# Kind: settle

Settle unit, made by the driver once every review batch of an output is back (conventions section 0, "Unit kinds", "Review
rounds"). No hand brief: this file is the brief. Common rules: corpus-unit, SKILL.md. Sonnet.

## Find your inputs
The driver's JSON line in your prompt gives: `folder` (yours), `step`, `before` (= `given.jsonl` in your folder: the records of the
output as written), `fix_list` (= `fix-list.txt`: their IDs, all of them), `reviews` (the folders of the review batches; each has
the answers in `out.jsonl`), `packets` when the step has a packet plan, `brief_was` (the brief of the step's root unit; its `kind:`
line names the kind file of the method that wrote the records). Read `given.jsonl`, `brief_was` and every `reviews` `out.jsonl` in the
first turn (one JSON line per answer: `id` or `new`, `answer`, `detail`).
The method that wrote the records is the kind file named by `brief_was` (`corpus-unit/kinds/<kind>.md`, its "Check while writing"
and format sections): the same rules apply to what you write. Rules file and record format by heading.

## What to do
- Each `missing` answer (`new`): a scenario the output lacks. Check the claim: could a real image fall outside every class listed,
  by a source or a known writer (conventions section 7)? If it holds, write a new record or stub in the output's own form (case
  stub or invariant stub: `id`, `feature`, `area`, `kind`, `scenario`, `anchors`, `pointers`); the same record in an existing area
  is added nowhere twice. Its `id` is a final one, which the lint gate accepts and a `+` or a placeholder does not: the next free
  number of its feature (`<FS>-<FEATURE>-<NNN>`, or `<FS>-INV-<AREA>-<NNN>` for an invariant) after the highest of that feature in
  `given.jsonl`, the catalog files `catalog/<fs>/cases.jsonl` and `invariants.jsonl`, and the records you have added; each new one
  takes the next number. If it does not hold, log `NOTWRONG <what> <reason> <source>:<path>:<line>`.
- Each `unbuildable` answer or `QUESTION:` line on an existing record: check against the traces and sources. If it holds, correct
  the record in full (every field it touches: variants, edit values, `expected`, `checksum`, numbers, pointers); otherwise keep
  it and log why. A question the rules do not answer is not yours to rule: add the question to your summary and the record's
  `notes`; the orchestrator takes it to the user.
- Duplicates among the reviewers' new scenarios are one record. A retired record is never un-retired by a settle.
- `ok` answers need nothing.

## Output (your folder)
`out.jsonl`: every record of `given.jsonl`, changed or not, in its order, plus the new records. Records not on a review's list
stay byte for byte as given. `changed.txt` is made by the driver from the differences (`check-fix-scope.py`); you do not write
it. `log.md`: `READ` lines, one `FIXED <ID> <what>`, `ADDED <ID>` or `NOTWRONG ...` line per answer, `RECORDS <n>`.

## Gates
`lint-catalog.py <out> --kind <cases|invariants|ledger> --catalog <catalog>`, `check-citations.py <out> --sources <sources.json>`,
and `check-fix-scope.py` as its `--help` says for your folder (the driver runs it again on `done`; a change outside the fix list
fails the unit). Fix what they report.

## Summary-line counts
answers handled: fixed, added, rejected (not wrong), questions left; records changed.
