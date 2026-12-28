# Kind: coverage-read

Implements corpus-discover step 8, "Source coverage", item 4: a Sonnet unit per reading group of about 10,000 lines reads the
files the triage flagged or the skim sent to reading, and adds the forms the catalog lacks. Source coverage is a recall aid, not
the measure of completeness. Common rules: corpus-unit.

**Brief supplies:** the file list (`tree<TAB>path<TAB>lines<TAB>signals`; the signals name the anchors the triage found), the unit
slug, the area for its stubs.

**Read (by heading or line range; the driver builds no packet for this unit):** `rules.md` sections 0, 1, 6, 7. Search `catalog/<fs>/cases.jsonl` and `invariants.jsonl` (by field name and scenario;
skip retired) before writing anything. Checkout under `$CORPUS_SRC/<source>/<version>/`. Do not edit `catalog/`.

## Method

Read each file in full (by line range, a few hundred lines at a time), looking for on-disk forms, meanings and rules the catalog
does not hold: a structure, field, flag, value or interpretation; a check the reader or checker makes; a form a writer produces.

- **A missing form:** one stub line in `stubs.jsonl`: `{"id": "R-<unit>-<n>", "feature", "area", "scenario": "<form or rule>",
  "anchors": [...], "pointers": ["<source>:<path>:<line> <symbol>"], "kind": "case|invariant|recipe",
  "mistake": "..."}` (`mistake`: kind `enumerate`; none to name, no stub: a line in `held.md`). `R-<unit>-<n>` is
  provisional: the orchestrator numbers the stubs of all coverage units with `number-stubs.py` (corpus-discover step 5).
- **A missing object or class** for the variation step: a line in `leads.md` (`object<TAB>dimension<TAB>class`).
- **A test-suite file** is covered when its damage maps to an invariant (the checker-tests invariant list and `map.tsv`); say so in the
  log. A test that exercises a form no record holds is a stub.
- **A file that cannot affect the on-disk format** after reading (build glue, translations, harness, in-memory-only code): a row in
  `skipped.tsv` (`tree<TAB>path<TAB>reason`).
- **Compression:** conventions section 7, item 8: a lead about codec stream internals goes to `held.md`, no stub.
- **Leads units** (the brief names `leads.md` files of earlier reading units): for each lead, find the record that already states
  it (capped `rg`); if none does, write the stub (an `R-<unit>-<n>` stub as above, `"kind": "invariant"` for a rule) or
  the variation row, or list it in `held.md`.

## Output and log

`stubs.jsonl` (empty when none), `skipped.tsv`, `leads.md`, `held.md` (each may be empty), `out.md` (one line per file or lead:
covered by which ID, new stub, or set aside). `log.md`: one `READ <source>:<path>` line per file you read (`coverage.py` counts only
these) and `RECORDS <n>` = lines of `stubs.jsonl`.

## Before you finish

Every file of your list has a `READ` line or a `skipped.tsv` row; each stub's pointer resolves.

**Gates:** none, and no re-review of the unit itself (its step writes no records: `"output": "none"`): its stubs are re-reviewed
when they are elaborated, and the orchestrator reads the merged `skipped.tsv` reasons once per round. **Summary counts:** files read, set aside, stubs by kind.
