# Kind: repair

A unit failed, and the orchestrator handed it to you instead of reading its files. Finish it so it passes its gates, or say in
five lines why it cannot. Implements conventions section 0, "The orchestrator reads status lines, not outputs".

## Inputs

- **Brief supplies:** either nothing (the unit was requeued with this kind: your own unit folder is the one to repair, and the
  driver's line in your prompt names its original brief as `brief_was`), or the folder of the output that failed (a gate failed
  and you run as a separate unit; its original brief is the folder's brief that its section of `triage.md` names). Read the original brief
  first: its rules still hold.
- **Always:** `.corpus-work/<fs>/triage.md`, the section of the failed unit or gate: why it failed, the gate's last output lines,
  the worker's last log lines. The folder holds what the earlier run left: `out.jsonl` or other outputs, `log.md`, `run.out`.

## Work

1. Find the cause from the triage section and the folder. Common causes are a record that fails lint, a count line that does
   not match `out.jsonl`, a change outside the fix list, a missing output file, or a run cut short by a limit or timeout.
2. Fix the output in place. Keep the records the earlier run got right; change only what the cause needs. A run cut short
   finishes the remaining part of its original task. Never make a record pass by naming something that is not true of it: a
   locator, structure, offset, link or pointer you write must be the right one. If none exists (no `locators.tsv` row for the
   structure the edit hits), leave the record failing and say in your summary which row is missing.
3. Run the unit's gates yourself where you can: the commands in triage.md, or `lint-catalog.py` on your output with `--done`.
4. Append to the repaired folder's `log.md`: `REPAIR <one line: the cause and what you changed>`, and update the `RECORDS <n>`
   line if the output has one.

## Output

The repaired files in the failed unit's folder, the `REPAIR` line, and an empty `DONE` in your own unit folder (the one the
driver's line names).

## Not yours

A fault in a shared tool (a traceback in `tools/corpus/common/`), a question of scope, or a source that contradicts the rules
file: change nothing, and say which in your reply (still write `DONE`).

## Summary line

At most five lines instead of the usual one: the cause, what you changed, gate result, anything the orchestrator must decide.
