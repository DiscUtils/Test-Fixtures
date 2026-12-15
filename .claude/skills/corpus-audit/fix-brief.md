# Audit fix unit {unit} ({fs})

Judges confirmed that records in `catalog/{fs}/` are wrong. Your job is to apply their rulings in full and to find the same fault
elsewhere. Never reference any path under a folder named `Work` on the N: drive.

**Input.** `{folder}/given.jsonl` holds the records to fix, one per line; `{folder}/rulings.jsonl` holds the judges' rulings on them
(`why`, `evidence`, `fix`). Records are easier to read pretty-printed in `.corpus-work/{fs}/audit/view/<ID>.json`. Sources and their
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
scope (the records of `given.jsonl`); list the others (ID, one line why) in your notes for the orchestrator.

**3. Write.** `{folder}/out.jsonl`: every record of `given.jsonl`, changed or not, one per line in the same order, plus any sibling
you fixed. `{folder}/changed-ids.txt`: one ID per line, each record you changed. `{folder}/notes.md`: per ruling, what you changed or
why not; the siblings you checked, fixed and listed. Then check your work:
`python tools/corpus/common/lint-catalog.py {folder}/out.jsonl --kind {kind} --catalog catalog/{fs} --done`. If you have no shell,
say so in the notes and the orchestrator runs it.

Reply in two lines: rulings applied, siblings fixed and listed.
