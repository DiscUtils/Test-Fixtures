# Kind: preflight

Implements the units of corpus-discover step 2c, "Pre-flight", item 2 ("Known questions") and the scope work behind item 1. Three
tracks; the brief names one. All are reading or script units that hand the orchestrator facts so that it writes `rules.md` without
reading source. Common rules: corpus-unit.

**Brief supplies:** the track (`facts`, `keys-locators` or `other-writers`), the sources and tags, the output paths.

**Packet:** none. Read record-format sections 5, 7, 9, 10, 11 and 12 (only those), and for `keys-locators` also section 6.

## Track `facts`: answer the known questions of record-format section 12

Write `.corpus-work/<fs>/preflight/facts/answers.md`: one `##` section per question (the checklist of record-format section 12;
the brief adds format-specific questions), each answer a few lines or a small table, every claim with a pointer. "Not stated"
where the sources are silent; never guess. The usual set:

1. **Checker:** `none` where no program repairs the format, or those that there are end clean on a damaged volume (then `expected.checker`
   is left out, and the questions below fall away); else the non-interactive repair command line that repairs everything it can; its exit codes and what each means;
   whether they separate fixed, left and clean; the exit code of that very command on a
   sound volume (a `run` unit confirms it on a fresh one once the tools are installed); what aborts it; a proposed verdict mapping (clean, fixed, problem left, aborted).
2. **The log or state flags** that take a journal's place: who sets and clears them, what the reference reader does on a dirty volume.
3. **Reader open and read:** the mount or open path Phase 2 would observe, and which options change how existing forms are read.
4. **Reference kinds:** the allocator-placed structures a field edit must reach, each with how to locate it from fixed fields
   (formula as the code and the spec compute it); propose a closed list phrased like "the directory entry of path P".
5. **Edit values:** byte order, packings, and every derived value a field edit can invalidate (checksums, counts, backup copies).
6. **Compressed structures:** any in the sources.
7. **Objects:** what a reader resolves, and which structs each owns.
8. **Authority against reader:** where the reference reader deviates from the specification: spec says / reader does / pointers.
   Cap at 20 minutes of searching.
9. **Cut-off:** the oldest release tag in each cached history.

## Track `keys-locators`: scripts that write `keys.tsv` and `locators.tsv`

Write `scripts/make-keys.py` and `scripts/make-locators.py` in your folder and run them into it: `keys.tsv` and `locators.tsv` stay in your folder
too. The orchestrator installs the scripts under `.claude/skills/corpus-<fs>/scripts/` and copies the two files into `catalog/<fs>/`; you write in neither. The scripts take
`--lists` and `--out`. Model them on the
ext4 scripts: columns `key tool kind pointer` and `structure size locator kind pointer`.

- `keys.tsv`: `<tool>:<option>` (kind `option`) for every option of every writer and tool in `lists/recipe/`; `<tool>:env` for
  environment variables; `mount:<option>` for mount options; config keys as the format spells them. Follow `rules.md` section 4
  (an action or argument is not an option key of its own).
- `locators.tsv`: one row per on-disk structure of the on-disk struct list plus structures with no struct; `size` in bytes (empty
  when variable); `locator` in the reference kinds of `rules.md` section 5 using the formulas of `facts/answers.md`; `kind` `fixed`
  (a fixed place) or `field` (found through a field or a path); `pointer` the struct's definition. Cover every area of the format,
  not only the pilot's: every struct of the on-disk list, every structure a `rules.md` area names (logs, journals, metadata of
  each segment or object type), and the variable parts that follow a fixed part (a name, an attribute area, a descriptor list,
  table entries) as rows of their own with an empty `size`, offsets counted from the part's start. A structure missing here makes
  every later edit to it fail lint.
- Read `lint-catalog.py` for the columns it expects; make lint accept both files.

## Track `other-writers`: forms the reference writer does not produce

Identify on-disk forms that other writers (closed vendor systems, peer drivers, older versions) produce or rely on and that the
reference writer does not produce, or reader handles differently. Read the specification, the peer sources and, for comparison,
the reference reader's open and read path. Write `.corpus-work/<fs>/preflight/<track>/findings.tsv`, columns `area form writers
reference_behaviour kind pointer notes`, one row per form, not per field. `kind`: `case`, `invariant`, or `scope?` (a question for
the user). Write `summary.md` (under 40 lines): material findings only (those with no reference difference left out) and the scope
questions, each with a short explanation. Each area the brief lists gets rows or one line "nothing material". Cap about 25 turns.
Example row: `boot sector<TAB>jump instruction EB xx 90<TAB>vendor X<TAB>accepts also E9<TAB>case<TAB>spec 3.1<TAB>`.

## Before you finish

`facts`: every section exists and every claim has a pointer. `keys-locators`: both scripts run from a fresh shell, lint reads both
files, and every struct of the on-disk list has a `locators.tsv` row (list any left out, with the reason). `other-writers`: every area covered.

**Gates:** none (`keys-locators`: the lint run). **Summary counts:** questions answered / not stated; keys by kind and locators by
kind; findings by kind.
