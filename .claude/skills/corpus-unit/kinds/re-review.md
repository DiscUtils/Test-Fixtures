# Kind: re-review

Sampled or whole re-review of one output (conventions section 0, "Review rounds": "Sampled re-review", "What a reviewer does",
"Disputes"). No hand brief: this file is the brief. Common rules: corpus-unit, SKILL.md.

## Find your inputs
The driver's JSON line in your prompt gives: `folder` (yours), `step`, `records` (the unit's `out.jsonl`, in its own folder; its
`log.md` holds the worked numbers), `changed` (the file of IDs you review: the IDs a settle or fix changed, or the IDs of a sample,
`<step>/<unit>.sample-<k>.ids`, or all IDs of a whole re-review), `sample` (only in a step with `review: sample`: `true` = a sample
of the unit, `false` = all its records), `packets` (`context.md` plus `packet-<n>.md`: records, anchor rows, trace sections, source
excerpts; absent after a settle or fix), `brief_was` (the brief of the step's root unit: its `kind:` line names the kind file of
the method that wrote the records, and it gives the area and the check). Read `brief_was`, all packet files and the ID list in the
first turn.

A re-review after a settle or fix has no `sample` key and no packets: review only the IDs in `changed`, reading each record in
`records` and the trace sections and rules it names by heading or line range.

The rules that apply are the step's own: the kind file named by `brief_was` (`elaborate`, `inv-elaborate`, `check`,
`enumerate`, `map`, `version-read`, `version-decide`, ...), section "Check while writing" or its method. Rules file
`catalog/<fs>/rules.md` and record-format sections 2, 3, 4, 5, 7, 8 (by heading, only where a record needs them).

## What to check, per record
Ask the unit's own check questions of each record against the trace sections in your packet:
- every step of every route: each guard, default and parameter rule of the trace holds for this record's options, `requires`,
  `variants`; the result is the form the record names, not a neighbour;
- a field edit: the layout after the edit against the base layout (exact offsets and sizes), every derived value it can leave stale
  (checksum, copy, count, backup, derived flag) named in `checksum` or the edit;
- an invariant: `rule` is obeyed by every writer-made form (else it is a case); `break` produces the broken state it names;
  `also_breaks` links hold for every break element; `expected` per branch from the traces;
- every number the record states, recomputed (and the unit's worked numbers in its log);
- `expected`, branch by branch; a claim the traces cannot settle is `unobserved`;
- the `Mistake:` in `notes`: on this very image, what does the careless reader return, and does it differ from the right answer;
- a ledger row or past-form case: the question it stopped at in the step 5 order, the era and writer.
Also the completeness question for the record's object: could a real image fall outside every class listed, or a damaged image
break the structure in a way no invariant names. A missing form or rule is one line in your summary, not an error.
Not asked: whether a pointed-to line states the claim word for word. Do not edit the records; do not start agents; do not read
other units' logs; run no format program.

## Output (your folder)
What the driver does with your files depends on the step:
- **A step with `review: sample`** (the `sample` key is present): `errors.tsv`, `ID<TAB>what is wrong`, one line per record with an
  error, concrete enough to fix (field, value, expected); an empty file when none. Errors on a sample (`sample: true`) queue a
  whole re-review of the unit; errors on a whole re-review (`sample: false`) queue the unit's rework fix.
- **A step with `review: full`** (no `sample` key: the re-review after a settle or fix): the driver acts only on `disputes.tsv`.
  There is one re-review and no second settle, so every finding that stands goes in `disputes.tsv`, `ID<TAB>question`, one line
  per record, the finding stated as a question (field, value, expected); each becomes an `open` entry of kind `dispute` on that
  record. `errors.tsv` is ignored here: write it empty.
- **Either step:** `disputes.tsv` also holds a disagreement that stays after the unit's own check cannot settle it (a question
  the rules do not answer). In a sample step normally leave it out; when it has lines the driver queues the dispute unit and
  does not read `errors.tsv`, so put a record in one file only.
- `log.md`: `READ` lines and the numbers you recomputed.

**An enumeration output** (a step of kind `enumerate` or `inv-enumerate`; corpus-discover "Review of the passes"): the stubs are
not records to correct. Write the stubs the pass lacks to `missing.jsonl` (stub lines in the stub form of `kinds/enumerate.md`,
provisional keys continuing from the pass's highest), the stubs that are not on-disk forms (an option, an operation, a duplicate)
to `drop.tsv` (`key<TAB>reason`), those sorted into the wrong kind to `kind.tsv` (`key<TAB>case|invariant|recipe`), and an empty `errors.tsv`,
so no rework unit is queued. A stub whose `mistake` is missing or names one program's habit is dropped, or replaced: its key in `drop.tsv`, the
better stub in `missing.jsonl` under a new key. `apply-pass-review.py` applies the three files before `union.py`.

## Before finishing
Every ID of `changed` was looked at; `errors.tsv` exists (and in an enumeration re-review, `missing.jsonl`, `drop.tsv` and `kind.tsv` exist,
possibly empty). No gates.

## Summary-line counts
records re-reviewed, records with errors (or disputes), missing forms or rules named.
