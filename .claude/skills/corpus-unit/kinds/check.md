# Kind: check (step 5)

Brings 10 to 15 records of one area up to date with traces that are newer than they are. A fix unit: it changes only what `fix-list.txt` names.

**Brief supplies:** the area, and which bases finished units changed; bases are checked before the records built on them.
**Inputs:** `given.jsonl` (the records and every base they start from), `fix-list.txt`, the trace sections they name; record-format 1 to 6. A base that is not on the list is read
only.

**Method.** Put each record through "Check each record" of [elaborate.md](elaborate.md). Mend what fails: another route, a `requires`, a moved edit, a corrected answer. When a
writer route cannot give the form, build it by an edit. A record that no route can build stays as given, with `back` in `results.tsv` and a row in `back.tsv` (kind `elaborate`: the case
name in `old`, and a `reason`). A record that passes is copied unchanged.

**Output:** `out.jsonl` (every record of `given.jsonl`, in its order), `results.tsv` (`<ID> ok|fixed|back: <why>`), `back.tsv`, `log.md` with the worked numbers of each changed
route.
**Gates:** `lint-catalog.py <out> --kind cases --catalog catalog/<fs>`, `check-citations.py <out> --sources catalog/<fs>/sources.json`; the driver runs `check-fix-scope.py`.
**Counts:** ok, fixed, back; other records that need the same fix.
