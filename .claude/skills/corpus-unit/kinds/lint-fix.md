# Kind: lint-fix

Clears a lint or script report on given records or files: the closing fixes of corpus-discover "Done means" (a report from
`lint-catalog.py`, `check-citations.py`, `variation.py --check --done`, `sibling-scan.py`, `unmapped-anchors.py` or a re-review's
`errors.tsv`). A fix unit. Common rules: corpus-unit (a fix unit changes only what it was given).

**Brief supplies:** the report file (one problem per line: record or file, what is wrong), the records or files in scope
(`fix-list.txt`, `given.jsonl`), and any rule the fix depends on.

**Packet / inputs:** `given.jsonl` (the records on `fix-list.txt`), the report, the rules and record-format sections the problems
cite, the trace sections the changed records name. Do not edit `catalog/` or `tools/corpus/common/`.

## Method

1. Read the report whole in your first turn; group problems by cause (a vocabulary word, a broken link, a pointer that does not
   resolve, a missing field, a stale sibling text).
2. Fix each from the source: a pointer that does not resolve is re-pointed by reading the file at the cited tag (never by guessing
   a line number); a vocabulary or key problem is corrected to the spelling of the list it joins on (`keys.tsv`, `writers`,
   record-format vocabulary); a link problem is repointed to the surviving ID or the link is removed with a note; a sibling-scan
   hit is checked against the corrected record (git `log -p -1 -- <file>`) and corrected only if the old text was wrong there
   too, otherwise kept, with one line of why.
3. A problem that cannot be fixed without a ruling (a rule the rules file does not answer) stays: write it in the record's `notes`
   and in your summary. Never change a record to silence a check: a locator, structure or link chosen only because the lint
   accepts it is wrong. A missing `locators.tsv` row is named in your summary, not worked around.
4. Other records with the same problem are named in your summary, not changed.

## Output

`out.jsonl` (every record of `given.jsonl`, changed or not), `log.md` (one line per record: `changed: what` or `kept: why`;
`RECORDS <n>`). For a file that is not a record file (README, a TSV): the fixed file in your folder, same name.

## Before you finish

Rerun the check that produced the report on your output; it reports nothing for your records (or only the problems you listed as
needing a ruling).

**Gates:** the check named in the brief, plus `lint-catalog.py <out> --kind <kind of the records: cases, invariants or ledger> --catalog catalog/<fs>`, `check-citations.py`, and
`check-fix-scope.py` (driver). **Summary counts:** problems fixed, kept, left for a ruling; other records with the same problem.
