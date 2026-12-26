# Audit fix unit {unit} ({fs})

Judges confirmed that records in `catalog/{fs}/` are wrong. Your job is to apply their rulings in full and to find the same fault
elsewhere.

**Input.** `{folder}/fix-list.txt` names the records to fix; `{folder}/given.jsonl` holds exactly them, one per line; `{folder}/rulings.jsonl` holds the judges' rulings on them
(`why`, `evidence`, `fix`; a `scope` limits the fix and wins over it). Records are easier to read pretty-printed in `.corpus-work/{fs}/audit/view/<ID>.json`. Sources and their
cache folders are in `catalog/{fs}/sources.json`; placement and building rules are in `catalog/{fs}/rules.md` and
`.claude/skills/_shared/record-format.md` (build routes and field edits sections 4 and 5, `requires` and `variants` section 6,
expected words section 7, placement section 8).

**1. Apply each ruling in full.** Read the evidence lines yourself before you change anything. A ruling's `fix` may touch several
fields (`build`, `expected`, `variants`, `notes`, `requires`): change every one it names, and any other field of the same record the
change makes wrong. If the evidence shows the ruling is itself wrong, change nothing in that record and say why in your notes.
After changing a build, work out the layout of the image it now makes (structures, sizes, file length) and check it against every
rule, not only the one the ruling names: a fix can break a second rule.

**2. Look for siblings.** A confirmed fault is usually a mechanism, not a typo: a writer option with a precondition, a base image
whose features changed, a constant misread. Search the catalog (`Grep` over `catalog/{fs}/*.jsonl`) for other records that use the
same writer and option, the same base, the same constant or the same claim. Check each against the same evidence. Fix those in your
scope (the records of `fix-list.txt`: `check-fix-scope.py` refuses a change to any other); list the others (ID, one line why) in your notes for the orchestrator.

**3. Write.** `{folder}/out.jsonl`: every record of `given.jsonl` (the records of `fix-list.txt`), changed or not, one per line in the same order. `{folder}/changed-ids.txt`: one ID per line, each record you changed. `{folder}/notes.md`: per ruling, what you changed or
why not; the siblings you checked, fixed and listed. `{folder}/log.md`: a `READ` line per source you read and, last, `RECORDS <n>`
(the lines of `out.jsonl`; the merge counts them). Then check your work:
`python tools/corpus/common/lint-catalog.py {folder}/out.jsonl --kind {kind} --catalog catalog/{fs} --done`, and
`python tools/corpus/common/check-citations.py {folder}/out.jsonl --sources catalog/{fs}/sources.json` (invariants: with `--sites`).
Both must report 0 problems, also on pointers the record already had: the gate checks the whole record. A pointer to a definition,
comment or continuation line becomes the line that makes the test the record names; if none does, remove it. If you have no shell,
say so in the notes and the orchestrator runs it.

Reply in two lines: rulings applied, siblings fixed and listed.
