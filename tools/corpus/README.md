# Corpus tools

Scripts used by the `corpus-*` skills (`.claude/skills/`). Only the scripts a later run needs are kept here: the queue driver and
the assemblers, the recall and coverage aids, the version-survey scripts, the catalog checks
and the fixture tools. Working scripts of a single run stay
in the git-ignored `.corpus-work/` folder.

A generated file is committed in `catalog/<fs>/` only when comparing it over time in git is useful. Anything used only for the work
is regenerated from scratch each run in the git-ignored `.corpus-work/<fs>/`:

| Where | What |
|---|---|
| `catalog/<fs>/` | `README.md`, `rules.md`, `sources.json` (the sources, the authority, the top-level `writers` and the version-survey `survey` with `cutoff` and `releases`), `cases.jsonl`, `candidates.tsv`, `readers.tsv`, `writer-recipes.jsonl`, `ledger.jsonl`, `variation.tsv`, `map.tsv` (one map for every on-disk and invariant list: `list key cases not_relevant_reason`), `dups-decided.tsv`, `sources-skipped.tsv`; the whole layout: conventions section 1 |
| `.corpus-work/<fs>/lists/on-disk/`, `lists/recipe/`, `lists/invariant/` | The anchor and invariant lists, written by the extract scripts (`spec-anchors.py` among them). A tool that needs them fails until they are extracted; `lint-catalog.py` skips the checks that need them |
| `.corpus-work/<fs>/ledger-candidates.jsonl` | Ledger candidates for `change-points.py` |

Every tool is in `common/`, or in `phase2/` for the build, and works for any format. What differs per format is in the format's own skill (`.claude/skills/corpus-<fs>/`,
SI-106): its scripts, and an optional plug-in, `scripts/plugin.py`, which `gitrel.load_plugin` loads from there; a
spec-only format needs none. Each script's header says how to run it, what it reads, and which plug-in names it uses with the
default when one is missing. `change-points.py` needs `TREES` (the release tags of the git trees) and `checklist.py` needs `CORE_WRITERS`; the other names have defaults.

| Tool | Purpose |
|---|---|
| `common/driver.py` | The run's queue: unit kinds produce, fix, settle, xref, script; folder locks; per-step gates and review batches from `run-plan.json`; per step either the fixed produce-gate-review-settle-gate-re-review pipeline or `review: sample` (gate, then `sample` re-reviews one in four of a wave's units, or every unit whole with `--whole`, escalating to the whole unit and a `rework` fix unit on errors); gates run with the queue lock released; review batches and their packets built by the driver; disputes into a dispute unit; `retry-gate`; budgets; reaping a unit's processes at `done`; a concurrency suggestion from unit times; `status --short` (one line per step); unit packets built at `next` from the plan's `packet` |
| `common/dispatch.py` | Runs the driver's queue as headless workers (prompt: "Invoke the corpus-unit skill first, then read your brief."; a unit without a brief falls back to `<work>/briefs/<step>-<kind>.md`, then `<work>/kinds/<kind>.md`, then `.claude/skills/corpus-unit/kinds/<kind>.md`; a worker unit needs `<work>/run-facts.md`), then closes the wave with `--wave`; `--step-loop` keeps going through the units each wave queues (sampled re-reviews, reworks, settles, xrefs) until nothing is open or a stop condition (including `blocked by budget|pause|question` when open units are not handed out); prints one line with the done, failed and wave counts |
| `common/wave.py` | Closes one wave of a step: merge-ready, merge, sibling scan, commit, sample, one line in `PROGRESS.md` |
| `common/triage.py` | Writes `<work>/triage.md` from the driver state: one short section per failed unit (gates included: failing command and output tail; workers: exit, turns, stop reason, log tail, result text) ending in the `driver.py` command to run next, and one line per open question; `dispatch.py` runs it when it stops, so the orchestrator reads that file instead of logs |
| `common/merge.py` | Merges finished units' `out.jsonl` into a catalog file under a lock, with the `RECORDS <n>` check and the xref resolutions; moves the cases that a unit gave back to `candidates.tsv`, adds the units' gaps, then lints |
| `common/usage-report.py` | Units, turns, tokens and cost of a run by step, model and runner, for the report |
| `common/set-open.py` | Appends `open` entries (kind dispute or user) to records from an `ID<TAB>question` file; `--clear ID QUESTION` removes one |
| `common/casebook.py` | Library: the catalog of record format 6 (records, classes, names, limits); no command of its own |
| `common/candidates.py` | `<fs> add|check|report`: adds rows to `candidates.tsv`, checks it, and writes it as `not-covered.md` |
| `common/number-stubs.py` | `keys`: candidate keys where the units wrote provisional ids; `names`: case names for the judged candidates |
| `common/assemble-stubs.py` | The judged candidates (`--classes`, `--lines`) as elaboration chunks per area |
| `common/union.py` | Union of the two enumeration passes: joins the candidate lines worded alike (recall is counted by the judges) |
| `common/apply-pass-review.py` | Applies the re-review of the enumeration passes before `union.py`; `--check` is the gate of an enumeration unit |
| `common/results-check.py` | Gate of a step whose units are given records: each has a line in `results.tsv` and a record, or a row in `back.tsv` |
| `common/premap-anchors.py` | Maps the anchor keys that candidate lines name in `map.tsv`, before the map units |
| `common/merge-map.py` | Adds the map units' rows to `map.tsv`, after `number-stubs.py keys` |
| `common/unmapped-anchors.py` | Every anchor key (on disk, or with `--lists-dir` the invariant lists) is mapped in `map.tsv` to a case, a candidate or a reason |
| `common/variation.py` | Assembles `variation.tsv` from the variation units' rows and checks it; `--check` checks the committed table as it is, without the row files |
| `common/packets.py` | Reviewer and unit packets: records, anchor and variation rows, pointed-to source excerpts once each, split at 1,500 lines; with `--rules-sections`, `--traces`, `--trace-match` also `context.md` holding only the rules and trace sections the unit needs. `driver.py` builds them itself for each review batch; the command line is for manual use |
| `common/lint-catalog.py` | The catalog is well formed and keeps the limits of the rule book that a script can count; `--done` (nothing left open), `--images DIR`, `--near [SHARE]` (sentences alike), `--kind` and `--catalog` for a unit's file, `--anchors`, `--report`, `--verbose` |
| `common/check-citations.py` | Every pointer's file and line (or spec section) exists at its tag; `--sites`: each code pointer names a check site |
| `common/check-fix-scope.py` | A settle or fix unit changed only the records it was given (record IDs only); writes the changed IDs for the re-review |
| `common/find-dups.py` | Pairs of cases and candidates that may be one form or one mistake; `--all-areas`, `--sentences`, `--decisions dups-decided.tsv`, `--done`, `--new`, `--exhaustive` |
| `common/sibling-scan.py` | Records that still carry text which a change removed from another one |
| `common/coverage.py` | Every file under the `paths` of `sources.json` is pointed to, read (`READ` lines of the worker logs) or set aside; `--presort` |
| `common/triage-uncovered.py` | Flags uncovered files that name on-disk structures, call the format library, run a writer, or are samples |
| `common/follow-includes.py` | Project headers the sources include (one level) that `sources.json` does not fetch yet |
| `common/spec-anchors.py` | From specification text: layout rows to `.corpus-work/<fs>/lists/on-disk/spec-layout.tsv`, MUST/SHALL/SHOULD/MAY sentences to `lists/invariant/spec-rules.tsv` |
| `common/change-points.py` | Version survey: the change points from past-form cases, ledger candidates and the keys file (`catalog/<fs>/change-keys.json`), with the release ranges of older forms |
| `common/checkpoints.py` | Version survey: the smallest set of releases with one inside every range, plus the cut-off (`--fs <fs>`; long-term releases from the optional `catalog/<fs>/long-term.json`); its `releases` go into `survey.releases` of `sources.json` |
| `common/blind-review.py` | The closing gap check: briefs and runs of listers, matchers, a grouper and judges, and checks of what they wrote |
| `common/audit-sample.py` | The closing sample: draws finished cases for a judge, with class and answer taken out; `--rates` turns the verdicts into error rates |
| `common/to-format-6.py` | Converts a catalog of an older record format to format 6, once |
| `common/rename-cases.py` | Gives a format's cases their new names, once per format |
| `common/id-census.py` | `count` and `check`: counts every case name before and after a renaming, against `names.tsv` |
| `common/new-fixture.py` | `<format> <slug>`: checks the slug rule and that it is free, then copies the fixture template into `images/<format>/` (`_shared/fixture.md`) |
| `common/fixture-log.py`, `fixture-log.ps1` | The portable build logger, standard library only and plain PowerShell 5.1: `run -- <cmd>`, `start`/`stop`, `note`, `merge`, into `<slug>.build.json`; each entry with its machine role (`--on`) and `cases_introduced` (`--case`), paths written as `$REPO`, `$WORK`, `$MOUNT`, `$TOOLS` (`FIXTURE_LOG_<NAME>`) |
| `common/pack.py` | Plans which cases share an image (`packing.json`), keeping conflicting settings apart |
| `common/content.py` | The deterministic content generator of the fixtures' files |
| `common/fsop.py` | File operations of a build that need ioctls (fs-verity, fscrypt, ext4 online changes) |
| `common/fusemount.py` | One command on an image mounted by a FUSE driver |
| `common/loopdev.py` | One command with an image attached to a loop device |
| `common/gdbcut.py` | One build VM call with the kernel debugger at a writer's cut point |
| `common/poke.py` | Writes bytes into an image file at an offset |
| `common/replay.py` | Rebuilds a fixture's image from its log on a fresh image (placeholders put back) and compares the rebuild's tally with the fixture's |
| `common/regen-fixture.py` | `<catalog> <slug>...`: regenerates every sidecar but the build log from image and log (`phase2/observe.py`, or the format's own; the keys file; the readme's facts paragraph) and validates them once; `--readme-only` |
| `common/migrate-build-log.py` | `images/<catalog>`: migrates build records to the current schema losslessly (placeholders, `cases_introduced`, no configuration, no store copy); `--check` |
| `common/unlock-fixture.py` | `<catalog> <owner>`: starts `<owner>-unlocked`, which shares the owner's image and carries its keys file |
| `common/tally.py` | Which cases an image holds: facts from the format's tally part (`tally_<catalog>.py`, the only parser of dump output) and `tally-rules.tsv`; `aimed`, `elsewhere`, `checksums`, `rematch`, `facts-md`, `check-rules`, `compare` |
| `common/tally_ntfs.py` | The tally part of NTFS |
| `common/lvm_inside.py` | Library: what is inside an LVM disk set, from the log's commands |
| `common/rule-check.py` | Tally rules that need a look: a rule that holds where the form is not |
| `common/checklist.py` | `build`: the checklist of a frozen catalog with each case's rule, home fixture and marks; `report`: the coverage report; `--fs <fs>` required, `CORE_WRITERS` from the plug-in |
| `common/expect.py` | The `expect` block of each manifest (`fixture.md` 3.1) from build log, views, tally and the catalog's tables; `--check` |
| `common/linux-answer.py` | The same for a set whose view is what Linux returned: each place where Linux' own answer would fail, with the reason from `expect.tsv` |
| `common/system-view.py` | Whether the original system's own answer to each disk passes as a right one (`fixture.md`); what stands all the same is in `system-view-ok.tsv` |
| `common/apply-answers.py` | Settled answers as rows of `catalog/<fs>/expect.tsv`, and the blocks that follow |
| `common/written.py` | What the build log asked for against what the view says |
| `common/readers-table.py` | `<fs> [--check]`: `catalog/<fs>/readers.tsv` from the observations, what each reader and checker did with each image |
| `common/compare.py` | A fixture's observation and the tally's case entries against each case's expectation; a refusal passes when it is expected |
| `common/lint-fixture.py` | A fixture against the schemas in `schemas/` (with `jsonschema` when installed) and `fixture.md`: names, view keys against the `rules.md` registry (no numbers in `named` keys), `verify-manifest.py`'s file checks, one release per fixture, the tally's case entries against the view and dump |
| `common/lay-out.py` | Standalone (no repository imports): the files of a fixture of several files at their places in a new folder, the path to open printed. A parent named by a full path (`full_path`): the folder's name is filled up and the placeholder replaced by the real path |
| `common/verify-manifest.py` | Standalone (no repository imports): every image, view, dump and tally of a manifest present (plain or as `<file>.zst`, read with `zstandard` only when one is met), of its `bytes` and `sha256`, an image of its container; a `.zst` also of its `published` size and hash. How a consumer checks a downloaded fixture set |
| `common/publish.py` | `<catalog> --store DIR... --out DIR [--upload] [--repo DiscUtils/Test-Fixtures]`: assigns each fixture a release `<catalog>-<N>` (at most 800 assets, slug order, a published fixture never moves), compresses what is missing to `<out>/<file>.zst` (seekzstd), writes `published` into the manifests; prints one summary line. Without `--upload` it only prepares; `--upload` creates the missing releases and uploads the missing assets with `gh`, which publishes (a person runs it) |
| `common/fetch.py` | `<catalog> [--to DIR] [--only slug,...] [--base-url URL]`: downloads the `.zst` the manifests name (`<base-url>/<published.path>`) that are not already there with the published size and SHA-256, into `images/<catalog>/` by default; standard library only; a folder of the same layout works as `--base-url` |
| `common/seekzstd.py` | Standalone (needs `zstandard`): writes, checks and describes the zstd seekable format every published fixture file uses (`<file>.zst`, level 8, 4 MiB frames); `release OUTDIR INDIR...` compresses a catalog's images, views, tallies and dumps for a release, skipping files already done; `verify` checks a `.zst` against its original through plain `zstd -d` and through random reads of the seek table |
| `common/store-pack.py` | Compresses the images of the store to `.zst`, checked against the manifests |
| `common/fixturelib.py` | Library for the fixture tools: the slug rule, the sidecar schemas and `validate_written` (each writer's last step), the case checks, the scoped-key registry |
| `common/gitrel.py` | Library: optional plug-in loading, batched git (one `cat-file --batch` per checkout, bulk `name-rev`, one `log -p` for many needles), the `.corpus-work/<fs>/` paths and lists, pointers, source text |
| `common/memlimit.py` | Library: a memory limit for a Python tool |
| `phase2/` | The Phase 2 engine: `build-design.sh <slug>` runs the build flow; `prepare.py`, `build.py`, `observe.py`, `view.py` (the view alone again), `vmjob.py` (inside the build VM), `envlib.py`; `formats.py` is the contract of a format's plug-in, `corpus-<fs>/scripts/phase2.py` (corpus-build section 6) |
| `phase2/tests/` | `test_engine.py` (runs anywhere), `test_e2e.py` (WSL as root: three made-up formats through the whole build flow in the VM) |
| `common/tests/` | `d/run_test.py` (driver), `lint/test_lint.py`, `lint/test_citations.py` and `lint/test_candidates.py`, `audit/test_blind.py` and `audit/test_sample.py`, `tools/run_tests.py` (the other tools), `fixture/test_fixture.py` (the fixture tools) |

## Setting up a fresh machine

1. **Python 3.9 or later**, and the packages in `requirements.txt` (`libclang`, `zstandard`, and `jsonschema`, without which the
   schema checks are skipped):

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
python3 tools/corpus/common/lint-catalog.py catalog/ext4 --done --images images/ext4
python3 tools/corpus/common/variation.py --fs ext4 --check --done
python3 tools/corpus/common/check-citations.py catalog/ext4/cases.jsonl catalog/ext4/sources.json
python3 tools/corpus/common/check-citations.py .corpus-work/ext4/lists --sources catalog/ext4/sources.json
python3 tools/corpus/common/unmapped-anchors.py --fs ext4
python3 tools/corpus/common/unmapped-anchors.py --fs ext4 --lists-dir .corpus-work/ext4/lists/invariant
python3 tools/corpus/common/find-dups.py catalog/ext4/cases.jsonl --decisions catalog/ext4/dups-decided.tsv --done
python3 tools/corpus/common/coverage.py --fs ext4
python3 tools/corpus/common/candidates.py ext4 check
python3 tools/corpus/common/readers-table.py ext4 --check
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
