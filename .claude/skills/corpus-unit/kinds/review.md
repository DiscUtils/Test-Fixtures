# Kind: review

Review batch, made by the driver for a step with `"review": "full"` (conventions section 0, "Review rounds"). No hand brief:
this file is the brief. Common rules: corpus-unit, SKILL.md. Haiku by default; mechanical, against a packet.

## Find your inputs
The driver's JSON line in your prompt gives: `folder` (yours), `step`, `batch` (batch i; the line has no count of batches),
`batch_records` (your `batch.jsonl`: the records you review), `records` (the whole output, for context only), `packets`
(`context.md` and `packet-<n>.md`; or `packets_error` set: say so in your summary and stop), `brief_was` (the brief of the step's
root unit: its `kind:` line names the kind file of the method that wrote the records, and it names the area and the check). Read
`batch.jsonl`, every packet file and `brief_was` in the first turn. Do not read logs of other units or whole trace, rules or skill
files.

## The question
Two questions, and nothing else:
1. **Could a real image fall outside every class listed here?** A yes is a missing case. For each object in the batch, with its
   rows of `variation.tsv` and anchor rows in the packet: go through the dimensions of record-format section 11 and check each
   boundary has a class on both sides. Only classes some source defines or a known writer produces count (conventions section 7,
   scope).
2. **Can each record be built** from what it says? The route's options exist (rules.md and tool-options rows), `requires` and
   `excludes` are consistent, a field edit has a structure, offset, size and base, an invariant's `break` names a base case in which
   the edited structure exists.

Not asked: whether a pointed-to line states the claim word for word. Phase 2 builds and observes that.
The step's own check (what the produce unit checked, in the kind file named by the `kind:` of `brief_was`; `step` is the step's name) is the
completeness question for an enumeration or map step: ask that question of your batch instead of question 1 where the kind file
says so.

## Output
`out.jsonl` in your folder: one JSON line per answer, `{"id": "<record ID>" or "new", "answer": "<ok|missing|unbuildable>",
"detail": "<one line>"}`. `ok` for each record with nothing to add (one line per record, kept short). `missing`: a scenario the
batch lacks: `new`, with the object, dimension, class and a pointer or the reasoning in `detail`. `unbuildable`: the record, and what
cannot be built. Do not edit the records; do not start agents; run no format program. A question the rules do not settle is a
question line, not a ruling (`detail` starts `QUESTION:`).

## Before finishing
One answer per record of `batch.jsonl`; `log.md` has `READ` lines for every file read and `RECORDS <n>` (answers). No gates.

## Summary-line counts
records reviewed, ok, missing cases named, unbuildable.
