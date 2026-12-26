# Kind: xref

Xref unit: resolve one `ref:<area>/<description>` placeholder in a finished output to a record ID (conventions section 0, "Unit
kinds"; `merge.py` applies the result and refuses while an xref is open). No hand brief: this file is the brief. Common rules:
corpus-unit, SKILL.md. Small: at most 8 turns.

## Find your inputs
The driver's JSON line in your prompt gives `folder` (yours), `step`, `ref` (the placeholder, `ref:<area>/<description>`) and
`from_unit` (the unit whose output holds it). The area's features are in `catalog/<fs>/rules.md` section 0. Read nothing else,
except the record or list element of `from_unit`'s `out.jsonl` that carries the placeholder, to learn what the link is
(`also_breaks`, `requires` or `interacts_with`) and so which kind of record it points at (`rg -F` the placeholder, capped).

## What to do
Find the one record in the catalog of the kind the link needs: an invariant ID for an `also_breaks` link, a case ID for a
`requires` or `interacts_with` link (`catalog/<fs>/invariants.jsonl` or `cases.jsonl`; `rg -i` on a few words of the
description, capped with `-m 20`; skip `"status": "retired"` lines), that is the form or rule the placeholder describes. Every area
has IDs by now (the owning step has merged); a record that fits only partly is not it.
- One record fits: `resolved.tsv`, one line `<placeholder><TAB><ID>`, the placeholder copied exactly. Write `DONE`.
- Several fit: take the most specific; say so in the summary.
- None fits: the unit fails. Write no `resolved.tsv` line and no `DONE` (a unit with no `DONE` is a failure, and the driver
  refuses `done` without a line for the placeholder). Name the lead in the summary line: the placeholder, the form or rule it
  describes, and one source pointer from a capped `rg` (`<source>:<path>:<line> <symbol>`). The orchestrator takes the lead to the
  owning area as a stub; no stub and no `none` line comes from here.

## Output (your folder)
`resolved.tsv` (one line) and `DONE` when one record fits; otherwise only `log.md`. No gates.

## Summary-line counts
resolved to an ID, or failed with the lead named.