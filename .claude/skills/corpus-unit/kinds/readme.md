# Kind: readme

Implements corpus-discover "Report": write `catalog/<fs>/README.md` at the end of a phase (or a paused run). One produce unit.
Common rules: corpus-unit.

**Brief supplies:** the facts the README states that no script can count: current-as-of tags (the sources pinned, run dates, the
acceptance wording), the audit results and where their table is, the known gaps with the user's rulings, the next-phase items
(older writers needed, mount-option-dependent rules, other-writer specifics, cut-offs and checkpoints). Each fact has its source
file; take numbers from there, not from memory.

**Packet / inputs:** conventions section 1 (the README: its sections in order, what each holds, sections 1 to 5 under about 150
lines, classes not records, no pointer to a work file), another format's README as the model of tone and layout, `catalog/<fs>/`
(`rules.md`, `sources.json`, `variation.tsv`, `map.tsv`, the ledger, recipes), and the audit skill's "Report" section. Do not edit
`catalog/`: write `README.md` in your unit folder (the orchestrator installs it).

## Method

- Rewrite every section; never append. No earlier runs, rounds or amendments: git holds history.
- **Current as of** only when the checks pass. **State:** counts by script, said how in `log.md`: cases by status and confidence,
  invariants by area and expected reader word, variation objects and classes by kind, map keys mapped and `not-relevant`, ledger
  rows by `recorded_as`, recipes, rules version, audit per wave (auditors, confirmed major and minor, rejected, the yield trend) and
  what was not measured (say so).
- **Known gaps** per class, not per record: forms excluded although valid and why, source lines no audit wave attacked (give the
  share), keys that map to no invariant, checkpoints diffed for fewer tags than extracted, anything `rules.md` lists as open.
- **For the next phase:** older writers needed, the recipes file and what it is for, rules that depend on a reader option, forms
  other writers produce that the reference does not exhibit (listed by class), the cut-off and the checkpoints with what each
  covers.
- **Features:** one line per case feature prefix and per invariant area, from the records, none for a prefix not in use.

## Before you finish

`python tools/corpus/common/lint-catalog.py <your README.md> --kind readme --catalog catalog/<fs>` reports 0 problems (sections in
order, a Features line per prefix in use).

**Output:** `README.md`, `log.md` (`READ`, `RUN` lines, `RECORDS 0`). **Gates:** the lint run. **Summary counts:** lines per section,
lint result.
