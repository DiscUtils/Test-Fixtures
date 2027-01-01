# Kind: fix

Corrects listed records or finishes a failed unit. Nothing is ever done again from the start: a redo brings as many new errors as it removes. Without a `part:` a rework of the
driver is part `fix`; a unit requeued with this file as its brief is part `repair`.

## Part fix: listed records with errors
**Inputs, from the driver's line:** `before` (`given.jsonl`: the records and their bases), `fix_list` (IDs that may change; `+<ID>` allows a new record), `errors` (`errors.tsv`,
`<ID> <what is wrong>`) or the reasons in the brief, `brief_was` (its kind file has the checks that apply), `packets`.
1. Check each finding against trace and source first. If it does not hold, keep the record: `NOTWRONG <ID> <reason> <pointer>` in `log.md`.
2. If it holds, correct every field that it touches and every value that follows from it, work out the layout of the image it now makes, and put the record through its method's
   checks: a fix can break a second rule. A mechanism is at fault more often than a typo: look for the same writer, option, base, constant or claim in the other listed records,
   and name those outside the list.
3. A record that cannot be made right stays as given: `back` in `results.tsv` and a row in `back.tsv` (kind `elaborate`: the case name in `old`, and a `reason`).
   An open question goes in `notes` and your summary.

## Part lint: a script's report on records or files
**Brief supplies:** the report and the scope. Group the problems by cause and mend each from the source. A pointer is found again by reading the file at its tag, never by guessing
a line; a word takes the spelling of its list; a link goes to the case that took over, or out, with a note. A hit of `sibling-scan.py` is changed only when the old text was wrong
there too.
**Never change a record to silence a check:** a locator, structure, link or offset that is there only because lint takes it is wrong. A missing row of `locators.tsv` is named in
your summary. Run the check again: only what needs a ruling is left. A file that is no record file: the mended file, same name, in your folder.

## Part repair: a unit or gate that failed
**Inputs:** its section in `.corpus-work/<fs>/triage.md` (the reason, the last lines of gate and log), its folder, its first brief (`brief_was`, or the one that `triage.md` names),
whose rules still hold. The folder is your own when the unit was requeued, else the one that your brief names.
1. Find the cause: a record that fails lint, `RECORDS <n>` that does not match, a change outside the list, a missing file, a run cut short.
2. Mend it in place. Keep what is right; finish what a cut run left. When nothing true can be written, leave the record failing and say what is missing.
3. Run the gates. Add `REPAIR <cause and change>` to that folder's `log.md`, and correct its `RECORDS`. `DONE` goes in your own folder.

A fault in `tools/corpus/common/`, a question of scope, or a source against `rules.md`: change nothing and say so. Your reply may have five lines.

## Output, gates (fix, lint)
`out.jsonl`: every record of `given.jsonl` in its order, those not listed byte for byte as given, new ones in place without the `+`. `log.md`: `FIXED`, `NOTWRONG` or `KEPT` per
problem, `RECORDS <n>`. **Gates:** the step's: `lint-catalog.py <out> --kind <cases|ledger> --catalog catalog/<fs>`, `check-citations.py <out> --sources catalog/<fs>/sources.json`,
and `check-fix-scope.py` (the driver runs it again). **Counts:** fixed, rejected, back, others with the same fault.
