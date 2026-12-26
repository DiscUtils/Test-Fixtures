# Kind: check

Implements corpus-discover step 4b, "Check records written before their traces (rerun path)". A fix unit of 10 to 15 records of one
area: step 4's check on the records as they stand. Common rules: corpus-unit (a fix unit changes only the records it was given).

**Brief supplies:** the area and the order constraint (bases are checked before the records built on them, or the bases changed by
finished units are given).

**Packet / inputs:** `given.jsonl` (the records, and every base they start from, whatever its area, never the whole catalog file),
`fix-list.txt` (the records you may change), the trace sections the records name, record-format sections 2, 4 to 8, `rules.md`
sections as in the step's `packet`.

## Method

For each record, run the "Check while writing" of the elaborate kind (corpus-unit, `kinds/elaborate.md`) against the trace sections:
every step of every route and base step, guards, defaults and parameter rules for the record's options and `variants`; the layout
after a field edit against the base layout and all layout rules; every stated number; `expected` against the reader traces.

A record that fails is fixed in `out.jsonl`: a changed or replaced route, an added `requires`, a moved edit, a corrected
`expected`, or a rebuild as a field edit. A form that cannot be built by any route stays recorded with `unobserved` or turns into a
field-edit build; it is never dropped. A record that passes is copied unchanged. Where one fix applies to records not on your list,
name them in your summary.

## Output

- `out.jsonl`: every record of `given.jsonl` on `fix-list.txt`, changed or not (a base not on the list is read, not output).
- `results.tsv`: `ID<TAB>ok|fixed|unbuildable: <why>` per record. The driver does not overwrite it.
- `log.md`: `READ` lines, worked numbers of each changed route, `RECORDS <n>`.

## Gates

`python tools/corpus/common/lint-catalog.py <out> --kind <kind of the records: cases or invariants> --catalog catalog/<fs>`, `python tools/corpus/common/check-citations.py
<out> --sources catalog/<fs>/sources.json`, and `check-fix-scope.py` (run by the driver) rejects any record not on the list.

**Summary counts:** records ok / fixed / unbuildable; other records needing the same fix.
