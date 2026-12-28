# Corpus tools

Scripts used by the `corpus-*` skills (`.claude/skills/`). Only the scripts a later run needs are kept here: the queue driver and
the assemblers, the recall and coverage aids, the version-survey scripts and the catalog checks. Working scripts of a single run stay
in the git-ignored `.corpus-work/` folder.

A generated file is committed in `catalog/<fs>/` only when comparing it over time in git is useful. Anything used only for the work
is regenerated from scratch each run in the git-ignored `.corpus-work/<fs>/`:

| Where | What |
|---|---|
| `catalog/<fs>/` | `README.md`, `rules.md`, `sources.json` (the sources, the authority, the top-level `writers` and the version-survey `survey` with `cutoff` and `releases`), `cases.jsonl`, `invariants.jsonl`, `writer-recipes.jsonl`, `ledger.jsonl`, `variation.tsv`, `map.tsv` (one map for every on-disk and invariant list: `list key cases not_relevant_reason`), `dups-decided.tsv`, `sources-skipped.tsv` |
| `.corpus-work/<fs>/lists/on-disk/`, `lists/recipe/`, `lists/invariant/` | The anchor and invariant lists, written by the extract scripts (`spec-anchors.py` among them). A tool that needs them fails until they are extracted; `lint-catalog.py` skips the checks that need them |
| `.corpus-work/<fs>/ledger-candidates.jsonl` | Ledger candidates for `change-points.py` |

Every tool is in `common/`, or in `phase2/` for the build, and works for any format. What differs per format is in the format's own skill (`.claude/skills/corpus-<fs>/`,
SI-106): its scripts, and an optional plug-in, `scripts/plugin.py`, which `gitrel.load_plugin` loads from there; a
spec-only format needs none. Each script's header says how to run it, what it reads, and which plug-in names it uses with the
default when one is missing. `change-points.py` needs `TREES` (the release tags of the git trees) and `checklist.py` needs `CORE_WRITERS` and `VOLUME_KINDS`; the other names have defaults.

| Tool | Purpose |
|---|---|
| `common/driver.py` | The run's queue: unit kinds produce, fix, settle, xref, script; folder locks; per-step gates and review batches from `run-plan.json`; per step either the fixed produce-gate-review-settle-gate-re-review pipeline or `review: sample` (gate, then `sample` re-reviews one in four of a wave's units, or every unit whole with `--whole`, escalating to the whole unit and a `rework` fix unit on errors); gates run with the queue lock released; review batches and their packets built by the driver; disputes into a dispute unit; `retry-gate`; budgets; reaping a unit's processes at `done`; a concurrency suggestion from unit times; `status --short` (one line per step); unit packets built at `next` from the plan's `packet` |
| `common/dispatch.py` | Runs the driver's queue as headless workers (prompt: "Invoke the corpus-unit skill first, then read your brief."; a unit without a brief falls back to `<work>/briefs/<step>-<kind>.md`, then `<work>/kinds/<kind>.md`, then `.claude/skills/corpus-unit/kinds/<kind>.md`; a worker unit needs `<work>/run-facts.md`), then closes the wave with `--wave`; `--step-loop` keeps going through the units each wave queues (sampled re-reviews, reworks, settles, xrefs) until nothing is open or a stop condition (including `blocked by budget|pause|question` when open units are not handed out); prints one line with the done, failed and wave counts |
| `common/wave.py` | Closes one wave of a step: merge-ready, merge, `relink-retired.py` over both catalog files and `variation.tsv`, sibling scan, commit (ending in the run plan's `trailer`), sample (whole on the step's first wave or with `--whole`), and one line appended to `PROGRESS.md` and printed; details go to `<work>/<step>/wave-<n>.log` |
| `common/triage.py` | Writes `<work>/triage.md` from the driver state: one short section per failed unit (gates included: failing command and output tail; workers: exit, turns, stop reason, log tail, result text) ending in the `driver.py` command to run next, and one line per open question; `dispatch.py` runs it when it stops, so the orchestrator reads that file instead of logs |
| `common/merge.py` | Merges finished units' `out.jsonl` into a catalog file under a lock, resumably, with the `RECORDS <n>` count check and the xref units' placeholder resolutions; refused while a unit of the merged units' step (or an xref unit) is open; ends with `relink-retired.py` and `lint-catalog.py --fix-symmetric` |
| `common/relink-retired.py` | Moves `interacts_with` links to retired records to their live `moved_to` of the same kind, or removes them; `--ref` relinks a unit's output against the catalog (a gate, first) |
| `common/usage-report.py` | Units, turns, tokens and cost of a run by step, model and runner, for the report |
| `common/audit-fixes.py` | A wave's confirmed findings as fix units (records with their rulings, brief filled) and a list of missing forms |
| `common/premap-anchors.py` | Maps on-disk anchor keys that the stubs named to their live cases in `map.tsv`, before the map units |
| `common/apply-pass-review.py` | The re-review of enumeration passes (`missing.jsonl`, `drop.tsv`, `kind.tsv`) applied to their stubs: each pass's `reviewed.jsonl`, the input of `union.py` |
| `common/case-to-rule.py` | Cases that are rules: numbers and seeds the invariant stubs, retires the cases as `moved-to-invariant`, relinks |
| `common/results-check.py` | Gate of an elaborate step: every stub given has a line in `results.tsv` and a record, or is a lead |
| `common/number-stubs.py` | Final IDs for the variation and interaction units' provisional stubs, and the same IDs in their variation rows |
| `common/assemble-stubs.py` | The duplicate units' merged stubs to per-kind stub files and elaboration chunks per area; `--classes` leaves out the rules the reader test pruned (to `pruned.tsv`); `--seed` puts them into the catalog |
| `common/union.py` | Union of the two enumeration passes: joins stubs worded alike and gives the final IDs (recall is counted by the duplicate units) |
| `common/packets.py` | Reviewer and unit packets: records, anchor and variation rows, pointed-to source excerpts once each, split at 1,500 lines; with `--rules-sections`, `--traces`, `--trace-match` also `context.md` holding only the rules and trace sections the unit needs. `driver.py` builds them itself for each review batch; the command line is for manual use |
| `common/variation.py` | Assembles `variation.tsv` from the variation units' rows and checks it; `--check` checks the committed table as it is, without the row files |
| `common/migrate-reader-words.py` | Rewrites record-format version 1 reader words to version 2 in `cases.jsonl` and `invariants.jsonl`, as text; `--check` only counts |
| `common/renumber.py` | Compacts a catalog's IDs: deletes `retired` records, numbers each prefix's live records 001..N, rewrites every reference token-exact in every catalog file, puts a deleted record's successor (or a neutral phrase) in place of every mention of it and of every dangling ID, then checks that no ID-shaped token names a missing record; id-map (old, new, kind) to `.corpus-work/<fs>/id-map.tsv`, with `--keep-map` also to `catalog/<fs>/renumbered.tsv`. Refuses while short forms of IDs (`DIR-007, -014`, `(021)`) are left and lists them in `.corpus-work/<fs>/short-forms.tsv` (`catalog/<fs>/not-ids.tsv` clears numbers that are none); rewrites the format's own skill too, and refuses while other files outside (`outside.tsv`) name IDs that change, until `--follow PATH ...` takes them along or `--leave-outside` lets them stay; `--dry-run`, `--report FILE`, `--strict` |
| `common/set-open.py` | Appends `open` entries (kind dispute or user) to records from an `ID<TAB>question` file; `--clear ID QUESTION` removes one |
| `common/lint-catalog.py` | Catalog files are well formed: schema, vocabulary, links, sort order, variation table rules; `README.md` has the sections of conventions section 1 in order and its Features section names exactly the feature prefixes and invariant areas in use; option keys against `keys.tsv` and edits against `locators.tsv` when the catalog has them |
| `common/check-citations.py` | Every pointer's file and line (or spec section) exists at its tag; `--sites`: each code pointer names a check site |
| `common/check-fix-scope.py` | A settle or fix unit changed only the records it was given (record IDs only); writes the changed IDs for the re-review |
| `common/find-dups.py` | Duplicate candidates: similar scenario or rule text, or overlapping pointers; `--decisions dups-decided.tsv`, `--done`; `--new <out.jsonl>` compares only a unit's records with the catalog and each other (a per-unit gate); `--exhaustive` scores every pair instead of the candidates |
| `common/unmapped-anchors.py` | Every on-disk anchor key (or invariant list key, with `--lists-dir .corpus-work/<fs>/lists/invariant`) maps in `map.tsv` to a record or a not-relevant reason |
| `common/coverage.py` | Every file under the `paths` of `sources.json` is pointed to, read (`READ` lines of the worker logs) or set aside; `--presort` |
| `common/triage-uncovered.py` | Flags uncovered files that name on-disk structures, call the format library, run a writer, or are samples |
| `common/follow-includes.py` | Project headers the sources include (one level) that `sources.json` does not fetch yet |
| `common/spec-anchors.py` | From specification text: layout rows to `.corpus-work/<fs>/lists/on-disk/spec-layout.tsv`, MUST/SHALL/SHOULD/MAY sentences to `lists/invariant/spec-rules.tsv` |
| `common/change-points.py` | Version survey: the change points from past-form cases, ledger candidates and the keys file (`catalog/<fs>/change-keys.json`), with the release ranges of older forms |
| `common/checkpoints.py` | Version survey: the smallest set of releases with one inside every range, plus the cut-off (`--fs <fs>`; long-term releases from the optional `catalog/<fs>/long-term.json`); its `releases` go into `survey.releases` of `sources.json` |
| `common/new-fixture.py` | `<format> <slug>`: checks the slug rule and that it is free, then copies the fixture template into `images/<format>/` (`_shared/fixture.md`) |
| `common/fixture-log.py`, `fixture-log.ps1` | The portable build logger, standard library only and plain PowerShell 5.1: `run -- <cmd>`, `start`/`stop`, `note`, `merge`, into `<slug>.build.json`; each entry with its machine role (`--on`) and `cases_introduced` (`--case`), paths written as `$REPO`, `$WORK`, `$MOUNT`, `$TOOLS` (`FIXTURE_LOG_<NAME>`) |
| `common/replay.py` | Rebuilds a fixture's image from its log on a fresh image (placeholders put back) and compares the rebuild's tally with the fixture's |
| `common/regen-fixture.py` | `<catalog> <slug>...`: regenerates every sidecar but the build log from image and log (`phase2/observe.py`, or the format's own; the keys file; the readme's facts paragraph) and validates them once; `--readme-only` |
| `common/migrate-build-log.py` | `images/<catalog>`: migrates build records to the current schema losslessly (placeholders, `cases_introduced`, no configuration, no store copy); `--check` |
| `common/unlock-fixture.py` | `<catalog> <owner>`: starts `<owner>-unlocked`, which shares the owner's image and carries its keys file |
| `common/checklist.py` | `build`: the checklist of a frozen catalog with each case's rule, home fixture and marks; `report`: the coverage report; `--fs <fs>` required, `CORE_WRITERS` and `VOLUME_KINDS` from the plug-in |
| `common/expect.py` | The `expect` block of each manifest (`fixture.md` section 3.1): derives it from the build log, views, tally and the catalog's tables, lists what they do not say, `--check` compares; `judge` is the comparison a test does |
| `common/lint-fixture.py` | A fixture against the schemas in `schemas/` (with `jsonschema` when installed) and `fixture.md`: names, view keys against the `rules.md` registry (no numbers in `named` keys), `verify-manifest.py`'s file checks, one release per fixture, the tally's case entries against the view and dump |
| `common/verify-manifest.py` | Standalone (no repository imports): every image, view, dump and tally of a manifest present (plain or as `<file>.zst`, read with `zstandard` only when one is met), of its `bytes` and `sha256`, an image of its container; a `.zst` also of its `published` size and hash. How a consumer checks a downloaded fixture set |
| `common/publish.py` | `<catalog> --store DIR... --out DIR [--upload] [--repo DiscUtils/Test-Fixtures]`: assigns each fixture a release `<catalog>-<N>` (at most 800 assets, slug order, a published fixture never moves), compresses what is missing to `<out>/<file>.zst` (seekzstd), writes `published` into the manifests; prints one summary line. Without `--upload` it only prepares; `--upload` creates the missing releases and uploads the missing assets with `gh`, which publishes (a person runs it) |
| `common/fetch.py` | `<catalog> [--to DIR] [--only slug,...] [--base-url URL]`: downloads the `.zst` the manifests name (`<base-url>/<published.path>`) that are not already there with the published size and SHA-256, into `images/<catalog>/` by default; standard library only; a folder of the same layout works as `--base-url` |
| `common/seekzstd.py` | Standalone (needs `zstandard`): writes, checks and describes the zstd seekable format every published fixture file uses (`<file>.zst`, level 8, 4 MiB frames); `release OUTDIR INDIR...` compresses a catalog's images, views, tallies and dumps for a release, skipping files already done; `verify` checks a `.zst` against its original through plain `zstd -d` and through random reads of the seek table |
| `common/tally.py` | The image tally: the facts of a fixture's images from the format's tally part (`tally_<catalog>.py`, the only parser of dump output) and the cases the case rules (`catalog/<catalog>/case-rules.tsv`) say the fixture holds, into `<slug>.tally.json`; `aimed` checks the cases the log introduces, `rematch` recomputes cases from the stored facts, `facts-md` writes `catalog/<catalog>/facts.md`, `check-rules` |
| `common/prove.py` | A fixture's passing cases as a merge unit: status, confidence, `trigger` and `proof` (`catalog/<fs>/triggers/`, `proofs/`), `producible_by`, `expected.observed` |
| `common/compare.py` | A fixture's observation and the tally's case entries against each case's expectation; a refusal passes when it is expected |
| `common/fixturelib.py` | Library for the fixture tools: the slug rule, the sidecar schemas and `validate_written` (each writer's last step), the case checks, the scoped-key registry |
| `common/gitrel.py` | Library: optional plug-in loading, batched git (one `cat-file --batch` per checkout, bulk `name-rev`, one `log -p` for many needles), the `.corpus-work/<fs>/` paths and lists, pointers, source text |
| `phase2/` | The Phase 2 engine: `build-design.sh <slug>` runs the build flow; `prepare.py`, `build.py`, `observe.py`, `view.py` (the view alone again), `vmjob.py` (inside the build VM), `envlib.py`; `formats.py` is the contract of a format's plug-in, `corpus-<fs>/scripts/phase2.py` (corpus-build section 6) |
| `phase2/tests/` | `test_engine.py` (runs anywhere), `test_e2e.py` (WSL as root: three made-up formats through the whole build flow in the VM) |
| `common/tests/` | `d/run_test.py` (driver), `lint/test_lint.py` and `lint/test_citations.py`, `tools/run_tests.py` (the other tools), `fixture/test_fixture.py` (the fixture tools) |

## Setting up a fresh machine

1. **Python 3.9 or later**, and the packages in `requirements.txt`:

   ```sh
   python3 -m venv ~/.venvs/corpus
   ~/.venvs/corpus/bin/pip install -r tools/corpus/requirements.txt
   ```

2. **git**, and for the Linux filesystems' extractors **Linux or WSL** with **gcc** (the preprocessor) and **libclang** (the
   `libclang` package in `requirements.txt` ships it; a system libclang also works). Each script's header names what it needs.

3. **The source cache.** Sources are never stored in the repository. Set `CORPUS_SRC` (default `~/.cache/corpus-src`) and fetch
   the sources named in `catalog/<fs>/sources.json` (the run's fetch step).

   Trees land in `$CORPUS_SRC/<repo>/<tag>`, for example `linux/v7.3` and `e2fsprogs/v1.47.4`. The version survey's older releases
   are fetched the same way, with `--tag`. The fetch script is shared: `tools/corpus/common/fetch-sources.sh --fs <fs>` (the cache is shared by every catalog; its sparse sets only grow).

4. **The build machine (Phase 2)** is set up by `corpus-base-setup`, then `corpus-host-setup` for any format but ext4; the order and the branches
   are in "Starting on a new machine" of [.claude/skills/README.md](../../.claude/skills/README.md).

## Checking a catalog

From the repository root of a corpus branch, with nothing else set but `CORPUS_SRC` (ext4 as the example; put the format's name in its place):

```sh
python3 tools/corpus/common/lint-catalog.py catalog/ext4/cases.jsonl --done
python3 tools/corpus/common/lint-catalog.py catalog/ext4/invariants.jsonl --done
python3 tools/corpus/common/lint-catalog.py catalog/ext4/sources.json catalog/ext4/map.tsv catalog/ext4/README.md --done
python3 tools/corpus/common/variation.py --fs ext4 --check --done
python3 tools/corpus/common/check-citations.py catalog/ext4/cases.jsonl catalog/ext4/invariants.jsonl catalog/ext4/sources.json
python3 tools/corpus/common/check-citations.py .corpus-work/ext4/lists --sources catalog/ext4/sources.json
python3 tools/corpus/common/unmapped-anchors.py --fs ext4
python3 tools/corpus/common/unmapped-anchors.py --fs ext4 --lists-dir .corpus-work/ext4/lists/invariant
python3 tools/corpus/common/lint-catalog.py catalog/ext4/variation.tsv --done
python3 tools/corpus/common/find-dups.py catalog/ext4/cases.jsonl --decisions catalog/ext4/dups-decided.tsv --done
python3 tools/corpus/common/coverage.py --fs ext4
```

Every check exits non-zero when it finds a problem or cannot do its job (the listing tools `find-dups.py` without `--done` and
`triage-uncovered.py` exit 0 with their candidates and non-zero only when they cannot run); none of them prints a default or an empty result in place
of an error.

A fix unit's list holds record IDs only, one per line (`+<ID>` allows a new record):

```sh
printf 'EXT4-DIR-002\nEXT4-DIR-007\n' > fix-list.txt
python3 tools/corpus/common/check-fix-scope.py --fix-list fix-list.txt --before given.jsonl --after out.jsonl --changed-out changed.txt
```

## Rules for scripts kept here

- Batch git (SI-057): never one git process per record; one long-running `cat-file --batch` per checkout, bulk `name-rev`, one
  `log -p` for many pickaxe needles (`gitrel.py`).
- Format-specific rules go in the plug-in, not in a common tool; a tool works without a plug-in unless it needs release tags.
- No machine paths. Source trees come from `CORPUS_SRC`, repository paths are relative to the repository root, and both are
  arguments with those defaults.
- The header says how to run the script and what it needs.
- New Python packages go in `requirements.txt`.
- Fail loudly: a missing file, a structure that cannot be parsed, a count that disagrees with the self-check, or a timeout is a
  non-zero exit, never a silent skip or an `ABSENT` row.
