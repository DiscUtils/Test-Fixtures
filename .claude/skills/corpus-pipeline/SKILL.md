---
name: corpus-pipeline
description: Main skill and entry point for the disk format conformance corpus in this repository - it holds the phases as designed (Phase 1 discover the scenarios, Phase 2 build them into fixtures and observe the official programs, Phase 3 consume) and says which corpus-* skill to run next. Use this whenever someone asks to add test images, fixtures or test cases for a filesystem or disk format (ext4, Btrfs, XFS, NTFS, VHDX, ...), asks where a format's corpus stands, asks "what's next" for the corpus, asks how the corpus phases fit together, or mentions the feature catalog, fixtures, views or manifests without naming a specific phase.
---

# Corpus pipeline: the phases, and what to run next

The corpus is a set of fixtures, each holding disk images and an independent description of what they hold, that any parser can be
tested against. It is a reader test plan for disk formats, not an encyclopedia of them. It is built in three phases; each produces
one artefact that the next reads. This skill holds the phases as designed, works out how far a format has come, and names the next
skill. It builds nothing.

Read [DESIGN.md](../../../DESIGN.md) for the reasoning, and [../_shared/conventions.md](../_shared/conventions.md) for roles, layout,
the record and the default scope. The fixture's files and schemas are in [../_shared/fixture.md](../_shared/fixture.md), the words
in [../_shared/glossary.md](../_shared/glossary.md).

## The phases

| Phase | Skills | What it does | Artefact |
|---|---|---|---|
| 1. Discover | `corpus-discover`, `corpus-invariants`, `corpus-version-survey`, then `corpus-audit`; ends with `renumber.py` | Find every scenario a reader can meet, from the sources, with enough structure to build each one; attack the catalog in waves up to a wave limit; compact the IDs | `catalog/<fs>/`: cases, invariants, version ledger; audit numbers in the README |
| 2. Build | `corpus-build` | Read the frozen catalog as a checklist; build a base fixture of the format tool's defaults, topic fixtures for the options and states the defaults cannot hold, volume-wide state fixtures and gap fixtures, each through the logger; tally it, record its view and dump with the official reader, checker and debug tool, replay its log, until every case is held in a fixture or on the not-covered list | Fixtures in `images/<fs>/` (images in the image store, never committed); `checklist.tsv`, `coverage.md`; `not-covered.md` |
| 3. Consume | `corpus-consume` | Run a parser against the fixtures and compare with their views | Deviation list, snapshots |

Beside every phase, use the format's own skills: `corpus-<fs>`, and `corpus-base-setup` and `corpus-host-setup` for the build machine. They hold its
scripts and particulars. A change to a shared file is made on the shared branch, never on a corpus branch ([../README.md](../README.md), "Branches"). A new format gets the branch `corpus-<fs>` from the shared one, with the skill `corpus-<fs>` on it; its tools are added to `corpus-host-setup`, which is shared. On a new
machine, start from "Starting on a new machine" in [../README.md](../README.md).

**A new format needs, for Phase 1:**

- `catalog/<fs>/sources.json` (the sources, the authority; `writers` come in corpus-discover step 2b) and `catalog/<fs>/rules.md`
  from [rules-template.md](../_shared/rules-template.md).
- `.claude/skills/corpus-<fs>/SKILL.md`: what is particular to the format, including its allow-list of build commands
  (conventions section 4).
- `.claude/skills/corpus-<fs>/scripts/plugin.py`, with the contract of conventions section 1 (`TREES` is
  needed for the version survey; `CORE_WRITERS` and `VOLUME_KINDS` for `checklist.py` in phase 3; the rest has defaults); none for a
  spec-only format.
- The anchor extractors in `corpus-<fs>/scripts/anchors/` (written in corpus-discover step 2) and the invariant-list extractors in
  `corpus-<fs>/scripts/invariants/` (corpus-invariants step 1), written as phase 1 reaches them.

The sources are fetched by the shared `tools/corpus/common/fetch-sources.sh --fs <fs>`; no per-format fetcher is written.

**Phase 1 discovers; Phase 2 builds and establishes the truth.** Every fact the corpus finally asserts about a case (that the form
exists, how to produce it, what the official reader and checker do with it) comes from Phase 2's observation on a running system,
not from Phase 1's reading. The goal of Phase 1 (no image in the wild falls outside the case set), its limit, and why it spends its
effort on recall are at the top of [../_shared/conventions.md](../_shared/conventions.md); its default scope is conventions section 7.

**An idea for Phase 2, not yet a step.** Where the reference reader or checker is open source, code coverage over the built
fixtures could serve as a referee for Phase 1's completeness: uncovered branches in the code that interprets on-disk bytes are
triaged (missing case, invariant, write/runtime only, dead code), not chased one image at a time. It is undefined on purpose; act on
it only if Phase 2 shows the case set has gaps. Discovery from the sources stays the generator of cases: the best source remains a
correct specification.

## How every phase runs

Every phase skill runs as an orchestrator with workers (conventions section 0). The session that loads it decides on Opus
(pre-flight, the rules file, questions, the report); the queue loop is `dispatch.py`, a script it runs in the background and
waits on. It reads status lines and `triage.md`, never unit outputs, and starts a fresh session from `.corpus-work/<fs>/PROGRESS.md`
at each step's end (conventions section 0, "The orchestrator reads status lines, not
outputs", "Keep the context small", "Models"). The orchestrator writes briefs (references to a `corpus-unit` kind, [brief-template.md](../_shared/brief-template.md)), run-facts, lessons and decisions only, and delegates all reading, checking and writing to units. Workers run on the smallest model that does the job, named on every
dispatch: Haiku for mechanical units (review batches, skims, text cleanup, lint fixes, script runs), Sonnet for writing and
checking, Opus only for corpus-audit's judges. Say so when you name the next skill, so the session starts in that mode.

**Anything reusable is a script.** Gates, merges, commits, packets, status, counts, sampling, sibling scans, ready checks and
`PROGRESS.md` lines are done by the scripts in `tools/corpus/common/`; a step that an agent or the orchestrator would repeat becomes a
script there. Every script prints as little as the job needs: one status or count line, details to a file read only when needed.
Cost is context size times turns, so each unit reads a packet built by script (its records, the trace and rules sections they need,
source excerpts), not whole files.

Each output has a fixed end. Records checked against the build and reader traces while they are written (discover steps 4 and 4b,
invariant elaboration, the survey's decisions, audit fix units) get a re-review, whole in the first wave and sampled after when
the first wave's correction rate is below 10%. Later changes are fix units with explicit record lists, never redos; each step has a budget in
`run-plan.json`. A run ends when its steps are done or their budgets are reached, with an honest report of what is left. Phase 1 has
a pre-flight once the sources, anchors and writers are in: the default scope, a short pilot for format-specific exceptions, every
scope question to the user at once, then one frozen rules file.

Phase 2 has no review rounds or audit waves: the catalog is frozen, and each fixture is built, tallied, observed and replayed
(corpus-build).

## Work out the state

| Check | Where | Means |
|---|---|---|
| Catalog README | `catalog/<fs>/README.md` | Read first: Current as of, State, Known gaps and For the next phase say where the catalog stands |
| Sources and rules | `catalog/<fs>/sources.json`, `rules.md` | Phase 1 has started; pre-flight done when `rules.md` is frozen |
| Variation table | `catalog/<fs>/variation.tsv`, `variation.py` | Objects without their rows, and classes without a case, are holes in the catalog |
| Anchor mapping | `catalog/<fs>/map.tsv`, `unmapped-anchors.py` | Unmapped on-disk anchor keys are holes in the catalog |
| Cases | `catalog/<fs>/cases.jsonl` | Count by `status` and by `confidence` |
| Lint and pointers | `lint-catalog.py --done`, `check-citations.py` | No "Current as of" line is written while either reports anything |
| Audit | README State, `.corpus-work/<fs>/audit/waves.tsv` | Waves run and their confirmed findings; no "Current as of" line until the wave limit is reached |
| IDs | `renumber.py catalog/<fs> --dry-run` | Anything to delete or rename means Phase 1 has not ended |
| Coverage (recall aid) | `coverage.py` | Source files not yet triaged |
| Invariants | `catalog/<fs>/invariants.jsonl` | Count, and invariant list items not mapped |
| Version ledger | `catalog/<fs>/ledger.jsonl` | Change points without a row |
| Run state | `.corpus-work/<fs>/PROGRESS.md`, `run-plan.json`, `driver.py status --short` | A paused run: steps done, open units, open questions, budget used |
| Checklist | `catalog/<fs>/checklist.tsv`, `checklist.py report` (`coverage.md`) | One row per case and invariant with its `home` fixture and `contained` mark; the headline figure and the uncovered forms, those with a rule first |
| Fixtures | `images/<fs>/*.manifest.json`, `*.tally.json`, `*.build.json` | The base, topic, volume-wide and gap fixtures built; each tally says which cases the fixture holds, each build log which cases it aims at |
| Fixture checks | `lint-fixture.py images/<fs>`, `verify-manifest.py`, `not-covered.md` | 0 problems and a clean set; every case held in a fixture or on the not-covered list |

If `PROGRESS.md` exists, read it first and resume from it and the driver's tables. Report the state as a short table: phase, state, the
one number that matters. The headline figure is **cases held in a fixture / cases in the catalog** (`checklist.py report`).

## Choose the next step

Take the first line that applies:

1. No `sources.json`, no frozen `rules.md`, an object without its variation rows or a class without a case, unmapped on-disk
   anchor keys, source files not yet triaged, or an open discover unit: `corpus-discover`.
2. No ledger, or change points without a row: `corpus-version-survey`. No `invariants.jsonl`, or unmapped invariant list items:
   `corpus-invariants`. The two can run at once.
2a. Steps 1 and 2 clean but the audit's wave limit (`rules.md` section 0) not reached, or a fix round without its targeted wave:
   `corpus-audit`. A round of fixes that changed more than about 50 records also gets its sampled audit there.
2b. Phase 1 done but `renumber.py --dry-run` reports retired records or gaps: run `renumber.py catalog/<fs>` once, then commit. Not when the format already has images (also in another
   worktree or the image store): then the IDs stay, and the README says that they are permanent.
3. The catalog is frozen and cases are not yet held in a fixture (a row of `catalog/<fs>/checklist.tsv` with `contained` `-`) or not
   on the not-covered list: `corpus-build`. With no base fixture yet, the base fixture of the format tool's defaults first (with the
   format's build machine and scripts), then the topic and volume-wide fixtures by each case's `home`, then gap fixtures from
   `coverage.md`. Fixtures that fail `lint-fixture.py`, or whose derived files are stale (`rules-changed`), are regenerated
   (`regen-fixture.py`, `tally.py rematch --all --fs <fs>`) first.
4. Everything above is clean: `corpus-consume`, in the parser's own repository.

Phase 1 is never finished for good: `README.md`'s "Current as of" line says which source versions the catalog is complete for, and a
later run against newer tags updates it. Phase 1 ends at the audit's wave limit, "accepted at the wave limit" (corpus-discover,
"Done means"), followed by the ID compaction; a wrong claim left is Phase 2's to find by building.

## Things only a person decides

Raise these as questions, as soon as they come up; do not settle them yourself, not even by taking your own recommended option
(in an unattended run, "Unattended runs" below applies instead). While one is unanswered, carry on with work that does not depend on it:

- scope exceptions found by the pilot, and anything else outside the default scope
- a later cut-off than the first release of the format
- the budget per step
- records still disputed after the one re-review
- whether a `not-relevant` or `could-not-trigger` case can be dropped
- which view of dirty or old-version fixtures a parser is held to
- which policy a parser applies to broken volumes (the corpus records what the official programs do; it sets no policy)

Settled for every format, so not asked again: the default scope (conventions section 7: a container's own layers, history from the
first public release with versions no current reader reads left out, Linux as the reference reader with other systems in `notes`,
compression as encoding, reader failures as results); the standing download approval (conventions, "Sources"); writers by role (reference writer, common writer, reference reader);
a form no writer produces goes by what the reference reader does with it; versions are mainline and upstream release tags, with no
back-ports; no whole-area redos; each case is placed in the base fixture when the format tool's defaults can hold it, else in the
topic fixture of the option or state it needs (corpus-build, "Where a case goes").

## Unattended runs

When the user says a run is unattended (overnight, away), a question does not stop it:
- A question the skills and the rules file do not answer: take the more inclusive option, write it in `PROGRESS.md` under "Open
  decisions" (the question, the option taken, the alternative, the records it touches), and go on. The user settles them on return;
  a reversal is a fix unit over those records.
- A usage limit: wait for the window to reset and resume (the account policy the user set); not a question.
- Commit locally after every step; never push, post or publish.
- At each step's end the orchestrator ends its session (conventions section 0, "Keep the context small"); the session that started
  it starts the next one from `PROGRESS.md` without asking.
- Anything that needs the user's hands (a download outside the standing approval, a credential, a paid document) is logged as an open
  decision and the work that needs it waits; the rest goes on.

## Starting a new format

Start small and go end to end before going wide: the base fixture and one volume-wide state fixture through all phases, so every skill,
including the view of a state whose log is replayed, is exercised before much effort goes into catalog breadth.
