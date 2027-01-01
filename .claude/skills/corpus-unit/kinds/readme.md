# Kind: readme (step 8, or when a run pauses)

One unit writes `README.md` for `catalog/<fs>/` in its folder; the orchestrator installs it. Sections, order and length are in conventions section 1. Another format's README is the
model.

**Brief supplies:** what no script can count: the source versions and dates, results of the gap check and the sample, the user's rulings on gaps, what the next phase needs. Take
each number from its file, never from memory. **Inputs:** `rules.md`, `sources.json`, `causes.md`, `areas.tsv`, `variation.tsv`, `map.tsv`, `gaps.tsv`, `not-covered.md`,
`ledger.jsonl`, `writer-recipes.jsonl`.

- Write every section anew; add nothing to old text, tell no history, point to no work file.
- **Current as of** only when every check of step 8 passes; else keep the old line and say so under Known gaps.
- **State:** counts by script, the command in `log.md`: cases by class, candidates by state, objects and classes, keys mapped and not relevant, ledger rows, open gaps, images built
  and proven; of the gap check the slices and lines read, needs, gaps, and how many listers named each; of the sample its size and mistakes. Say what was not measured. Call no low
  number proof.
- **Known gaps** by kind, not by record: forms left out and why, sources that nobody read (their share), older releases not compared, what `rules.md` leaves open.
- **For the next phase:** older writers and foreign tools needed, images to keep before a mount changes them, answers that depend on a reader's option.
- **Features:** one line per area in use, from its records.

**Gate:** `lint-catalog.py <your README.md> --kind readme --catalog catalog/<fs>`. **Counts:** lines per section, lint result.
