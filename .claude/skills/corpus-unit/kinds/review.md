# Kind: review (made by the driver)

This file is the brief of three kinds of unit: `review`, `re-review` and `settle`. Read `brief_was` first; its `kind:` names the kind file of the method, whose checks are yours
too. Read rules and record format by heading, only where a record needs them. A reviewer edits no record, runs no format program and reads no other unit's log.

**What is asked, in all three:** could a real or damaged image fall outside every form listed here (only forms that a source defines or a known writer makes count); can each record
be built from what it says; does the image show the mistake; does the answer follow from its authority; is the class right. Whether a cited line says the claim word for word is not
asked: the image will show it.

## Part review: one batch, for a step with `"review": "full"`
**Inputs, from the driver's line:** `batch_records` (`batch.jsonl`, yours), `packets` (when `packets_error` is set, say so and stop), `records` for context. Go through the
dimensions of record-format 10 for each object of the batch, with its rows of `variation.tsv`; each boundary has both sides. For each record: the route's options exist, `requires`
and `excludes` agree, an edit has structure, offset, size and a base that holds the structure.

**Output:** `out.jsonl`, `{"id": "<ID>" or "new", "answer": "ok|missing|unbuildable", "detail": "<one line>"}`: one line per record, and one `new` line per missing form with its
pointer. A question that the rules leave open starts with `QUESTION:`. **Counts:** ok, missing, unbuildable.

## Part re-review: a sample, or everything that changed
**Inputs:** `records` (the unit's `out.jsonl`; its `log.md` has the worked numbers), `changed` (the IDs that you review), `sample` (`true` a sample, `false` all; absent after a
settle or a fix), `packets` (absent then too). Put each record through the checks of its method against the trace sections, and compute each number again.

- **Key `sample` present:** `errors.tsv`, `<ID> <what is wrong: field, value, right value>`, empty when there is none. Errors in a sample queue a review of the whole unit; errors
  in a whole one queue a fix. A question that the rules do not answer goes to `disputes.tsv` (`<ID> <question>`) instead. A record stands in one of the two files only: with lines
  in `disputes.tsv` the driver does not read `errors.tsv`.
- **Key `sample` absent:** no second settle follows, and the driver reads `disputes.tsv` alone. Put every finding there as a question with field, value and right value;
  `errors.tsv` is empty.
- **An enumeration pass:** `missing.jsonl` (candidate lines, ids going on from the highest), `drop.tsv` (`<id> <reason>`: an option, an operation, a double, no mistake to name),
  `kind.tsv` (`<id> candidate|recipe`), and an empty `errors.tsv`. A bad sentence: the old id in `drop.tsv`, the better line in `missing.jsonl` under a new id.
  `apply-pass-review.py` applies them.

Every file named for your case must exist, empty if need be. **Counts:** records looked at, errors or disputes, missing forms.

## Part settle: act on the answers of all batches
**Inputs:** `before` (`given.jsonl`), `fix_list`, `reviews` (folders whose `out.jsonl` hold the answers), `packets`.
- `missing`: check the claim. If it holds, write the line or record in the output's own form, once. A new case takes the next free number of its area over all classes, counting the
  catalog, `candidates.tsv` (`old` and `into`), `names.tsv` and what other settle units of this step wrote. If it does not hold: `NOTWRONG <what> <reason> <pointer>` in `log.md`.
- `unbuildable` or a question: check it. If it holds, correct every field that it touches; else keep the record and log why. What the rules leave open goes in `notes` and your
  summary.

**Output:** `out.jsonl`, every record of `given.jsonl` in its order, untouched ones byte for byte, then the new ones; `log.md` with a line `FIXED <ID> <what>`, `ADDED <ID>` or
`NOTWRONG` per answer.
**Gates:** `lint-catalog.py <out> --kind <cases|ledger> --catalog catalog/<fs>`, `check-citations.py`, `check-fix-scope.py`. **Counts:** fixed, added, rejected, questions.
