---
name: corpus-pipeline
description: Main skill and entry point for the disk format conformance corpus in this repository - the eight steps that take a filesystem or disk format from its sources to published, proven images, what every run costs and who decides what, and which corpus-* skill to run next. Use this whenever someone asks to add test images, fixtures or test cases for a filesystem or disk format (ext4, Btrfs, XFS, NTFS, VHDX, ...), asks where a format's corpus stands, asks "what's next" for the corpus, asks how the steps fit together, or mentions the catalog, fixtures, views or manifests without naming a step.
---

# Corpus pipeline: the steps, and what to run next

The corpus is a set of disk images, each with an independent description of what it holds, against which any parser can be tested. It is a test plan for readers, not an
encyclopedia of formats. This skill says how far a format has come and names the next skill; it builds nothing itself.

[case-rules](../_shared/case-rules.md) says what a case is. [conventions](../_shared/conventions.md) has the working rules, [record-format](../_shared/record-format.md) the record,
[fixture](../_shared/fixture.md) the image and its files, [glossary](../_shared/glossary.md) the words, [DESIGN.md](../../../DESIGN.md) the reasoning.

## The steps

| Step | Skill | What happens | Through when |
|---|---|---|---|
| 1 sources | `corpus-discover` | fetch and pin; writers, readers, outside readers and where each runs | every source is in the cache at its version |
| 2 lists | `corpus-discover` | structures, checks, problems, MUST sentences, options, by script | every list's own count agrees |
| 3 candidates | `corpus-discover` | traces; every form a reader can meet, of any kind and age | nothing unmapped, no hole in `variation.tsv` |
| 4 judge | `corpus-discover` | class and sentence by the rule book, twice and blind | every candidate has a class or a reason |
| 5 record | `corpus-discover` | name, route and answer, checked against the traces | lint and citations are clean |
| 6 build | `corpus-build` | images by the format's own programs or by edits, tallied | every case is held by an image |
| 7 proof | `corpus-build` | systems and programs that are not ours read each image | `readers.tsv` meets case-rules D |
| 8 close | `corpus-discover` | lint, gap check, sample, a person's review of `not-covered.md`, README; then publishing (fixture.md section 1) | corpus-discover, "Done means" |

Older writers and broken forms go through the same steps. A result that disagrees with a record goes back to step 5, a new form to step 3. Afterwards a parser is run against the
set with `corpus-consume`, in the parser's own repository.

Beside these, use the format's own skill `corpus-<fs>`, and `corpus-base-setup` and `corpus-host-setup` for the build machine.

**A new format needs** a branch `corpus-<fs>` from the shared one ([../README.md](../README.md), "Branches") and on it `catalog/<fs>/sources.json` and `rules.md`
([rules-template](../_shared/rules-template.md)) and the skill `corpus-<fs>`: `SKILL.md` with what is particular to the format and its allowed build commands, `scripts/plugin.py`,
and its extractors, each written when its step comes. Its tools go into `corpus-host-setup`, which is shared. Go end to end with a little first: two pilot areas, the default image
and one image with a log to replay, before going wide.

## How a run works

The session that loads a step's skill is the orchestrator (conventions section 0). It decides, asks and reports; units do all reading, writing and checking, and `dispatch.py` runs
them in the background.

- **Models and cost:** conventions section 0. When you name the next skill, say that its session is an orchestrator on Opus and its units run on smaller models. `usage-report.py`
  shows where the tokens went.
- **Budgets.** Each step has one in `run-plan.json`, set by the user, as is a stop line for the whole run. A step that reaches it is reported as not done.
- **Accounts.** Which account works, and up to which share of its limit, is the user's word. Units go to the work account with `dispatch.py --runner work`. At a usage limit wait
  for the reset or change the account as the user allowed; it is no question and no failure.
- **Git.** Commit every finished step on the format's branch. Pushing, pull requests, releases and comments need the user's yes. A change to a shared file is made on the shared
  branch.

## Where does a format stand?

Read `catalog/<fs>/README.md` first, then `.corpus-work/<fs>/PROGRESS.md` if there is one, and resume from it. Then take the first line that applies:

| What you find | Next |
|---|---|
| no `sources.json`, or a source not in the cache | step 1 |
| no `writers`; lists missing or older than the pins in `sources.json` | step 2; where the extractors exist, only run them |
| `rules.md` missing or not frozen | the pilot (corpus-discover, "Before step 3") |
| `unmapped-anchors.py` or `variation.py --check --done` reports something; no `causes.md`; change points without a ledger row; files that `coverage.py` calls untriaged | step 3 |
| `open` rows in `candidates.tsv` without a judge's reason | step 4 |
| `wanted` rows without a record; `lint-catalog.py --done` or `check-citations.py` reports something; rows in `gaps.tsv` | step 5; a gap `image`, step 6; one that only a proof fills, step 7 |
| `checklist.py report` names cases that no image holds; `lint-fixture.py` or `verify-manifest.py` fails | step 6, the default image first; stale derived files are made again, not built |
| lint names cases without their readers in `readers.tsv` | step 7 |
| no gap check or sample in the README's State; no "Current as of" for these versions; releases missing | step 8 |
| all clean | `corpus-consume` |

A catalog with an `invariants.jsonl` or names without a class is of an older record format: `to-format-6.py` and `rename-cases.py` come first, once. After that a name changes
only when its case changes class (fixture.md section 1), since images hold the names.

`driver.py status --short` shows open units of a paused run. Report as a short table: step, state, the one number that matters. The headline is **cases with a proven image /
cases**: all cases, less those that `gaps.tsv` or `lint-catalog.py catalog/<fs> --images images/<fs>` names under `image` or `readers`.

A format is never finished for good: "Current as of" names the versions it is complete for, and a run against newer ones brings it up to date.

## What only a person decides

Ask as soon as it comes up, with an explanation, a proposal and the alternative, and go on with what does not depend on it. Do not take your own proposal as the answer.

- anything outside the default scope (conventions section 7), and a later cut-off than the first release
- what the rule book leaves open, and a change to it or to the record format
- budgets, accounts, stop lines; pushing and publishing
- downloads outside the standing approval (conventions, "Sources"), credentials, paid documents, installs on the host
- dropping a case that has an image, or leaving one unbuilt; the review of `not-covered.md`
- what becomes of an image that no outside reader confirms
- which answer a parser is held to where a strict and a lenient one stand, and on dirty or old volumes

Already settled, so never asked again: the default scope, the standing approval, that the reader under test justifies nothing and its failures are results, mainline and upstream
release tags only, and no redo of a whole area.

## Unattended runs

When the user is away, a question does not stop the run:
- Take the more inclusive option, and write question, choice, alternative and touched records into `PROGRESS.md` under "Open decisions". A reversal is a fix unit over those
  records. In judging, inclusive means that the candidate stays on the list; it gets no class and no image.
- Commit after every step; never push, post or publish.
- The orchestrator ends its session at each step's end, and the session that started it starts the next from `PROGRESS.md` without asking.
- What needs the user's hands or yes waits as an open decision; the rest goes on.
