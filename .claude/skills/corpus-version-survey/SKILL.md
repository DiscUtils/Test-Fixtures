---
name: corpus-version-survey
description: Survey how a filesystem's or disk format's on-disk form changed across driver versions or format versions, back to a cut-off, and add the past forms to the conformance corpus catalog with the older writer needed to build each. Use this when asked about format versions, format evolution, backward or forward compatibility, feature flags and their compat classes, migrations or upgrades on mount, whether an older kernel, tool or Windows build is needed to produce test images, or what changed between two versions. Part of Phase 1 (Discover), run after corpus-discover.
---

# Version survey: past forms, back to a cut-off

`corpus-discover` works off "now": the newest driver. Along the way it records past forms that today's code mentions ("in the past
we did X") and version-dependent items in `.corpus-work/<fs>/ledger-candidates.jsonl`. This skill takes those back in time: it finds the releases worth
reading, reads them for the changes already identified, adds the past forms as cases, and decides for each change which writer Phase 2
needs to build the past form.

The point is buildability, not exact dating: a past form needs to say which older writer, roughly which era, builds it. Phase 2
builds it on that writer and observes.

Output: new cases in `cases.jsonl` (past forms with an older `build.era` and `superseded_by` links), `survey` in `catalog/<fs>/sources.json`,
and `catalog/<fs>/ledger.jsonl`. Read [../_shared/conventions.md](../_shared/conventions.md) first.

## Workers

You are the orchestrator: you record the cut-off, write briefs, run the queue (conventions section 0), and report.

| Step | Unit (kind) | Writes (worker output under `.corpus-work/<fs>/version/`) | Model |
|---|---|---|---|
| 1. Cut-off | (orchestrator) | `catalog/<fs>/sources.json` (`survey.cutoff`) | - |
| 2. Change points | script unit `change-points.py` | `change-points/out.jsonl` | Haiku |
| 3. Checkpoints | script unit `checkpoints.py` | `catalog/<fs>/sources.json` (`survey.releases`) | Haiku |
| 4. Read checkpoints | one produce unit per checkpoint release | `<release>/out.jsonl` (past-form cases) | Sonnet |
| 5. Decide | one produce unit per about 8 change points, each record checked in the unit against the writer and reader traces of the older release (corpus-discover step 3b, traced at that tag) | `decide-<batch>/out.jsonl` | Sonnet |
| Review | step 5: `"review": "sample"` with the trace sections in the packet (conventions section 0, "Review rounds"). Step 4: the same, with the completeness question as the unit's check | `<step>/<unit>.re-review/`, `<step>/<unit>.review-<i>/` | Sonnet |
| Merge | script unit `merge.py`; `set-open.py` for disputes and user questions | `cases.jsonl`, `ledger.jsonl` | Haiku |

**Briefs** are references to the worker method (`../corpus-unit/SKILL.md`; the method of each unit is its kind file):

| Step | Brief: kind | The brief supplies |
|---|---|---|
| 2, 3 | script units | the script and its output |
| 4. Extractors, when they fail at an old tag | `version-extractors` | the extractors, tags and failures |
| 4. Read | `version-read` | the checkpoint release, the change points it covers, the source at that tag |
| 5. Decide | `version-decide` | the batch of change points, the checkpoint notes, the first free ledger ID |
| Review, settle, fix, xref | none (driver-made units use the `review`, `re-review`, `settle`, `fix`, `xref` kinds) | the plan's `briefs` entry, where the step needs a different check |

**Versions.** For an open-source format, mainline release tags of the kernel and upstream release tags of the tools; stable and
distribution branches and back-ports are out of scope. A release older than the git history (a tarball) is downloaded once by a
worker, with the user's approval, into the cache at `<name>/<version>/` like a document source (conventions, "Sources"); the fetch
script does not fetch it. For a closed driver, OS builds, read from the documentation published for each. For a format
with neither release tags nor dated documentation (registry hives, VMDK), the on-disk format version
(`format-version:<value>`): checkpoints are format versions, and software releases are not tracked. A format with both release tags
and format versions is surveyed by tags.
A case that only an older writer reaches records the format version in `build.era` as `older:<writer> format-version:<value>`; a
case the current writer reaches is era `latest`. Such eras arise only below the default cut-off (section 1); before the first, check that `change-points.py` and `lint-catalog.py` accept them.

## 1. The cut-off

By default the cut-off is the first release of the reference writer the sources cover (git history or dated documents), unless the
user sets a later one (conventions section 7, item 7). The cut-off is a real tag, since `checkpoints.py` indexes it. For a format
older than its tags it is the oldest release tag (one the tree's `TREES` `re` matches) in the git history of the reference writer or
reader; forms older than that are cases from the specification, not survey checkpoints. Where a tree has no tag that writes the
cut-off version, its tree cut-off is the first tag that does (the cut-off release is always a checkpoint), and a form only the
untagged releases wrote is built from a release tarball.
A later cut-off is a user decision taken at pre-flight; if the user set one, it is in `rules.md`. Record it as `survey.cutoff` in `sources.json`, with who decided.
A form that predates it is out of scope.

## 2. Collect the change points

A change point is a change in the on-disk form of something already in scope, so that an older release wrote it differently.
`change-points.py` collects them from what discover recorded:

- every past-form case (`superseded_by` set, or a `build.era` starting `older:`)
- every line in `.corpus-work/<fs>/ledger-candidates.jsonl` that describes a changed form, meaning or default (not merely "introduced in")

A feature that is merely new is **not** a change point: older releases did not write it at all, and its `build.era` already says
which writer builds it.

**One change point per change**, keyed by what changed (the field, flag or structure, and the kind: new meaning, new default, new
layout, removed form). The same change seen at several releases is one change point listing them. One line each: the key, what
changed, the releases, the cases involved, and the range of releases that wrote the older form.

## 3. Choose the checkpoints

Each change point needs one release inside the range that wrote its older form. Choose the smallest set of releases that has one in
every range (sort ranges by end; take each range's last release unless a chosen release already falls inside it), preferring
long-term releases. Add the cut-off release. `checkpoints.py` computes it for `survey.releases` in `sources.json` with the change points
each covers. If the list approaches one release per change point, new features have been counted as change points.

## 4. Read each checkpoint for the identified changes

One worker per checkpoint release, with the change points it covers and the source at that tag (`fetch-sources.sh --fs <fs> --tag <tag>`) or the
documentation for that version. It finds code by symbol, not by today's file names.

For each change point it writes the past form as a case (record-format section 2: a form no writer produces at its latest
release; a form the latest writer still writes is live, however deprecated, and gets an older-writer route instead): the scenario, `build` with the older writer and
era, `superseded_by` naming the current case (and `supersedes` on the current case), pointers into that tag.

It also runs the anchor extractors at that tag (`--at-tag`) and diffs them against today's lists by key; an item that differs and has
no case becomes a stub. An input an extractor declares as required only from a later tag gives a "not present at <tag>" row, not a
failure; an input that exists in a different form at the old tag makes the extractor fail until it handles that form, so a parse
failure never reads as "absent".

## 5. Decide, per change, which writer builds the past form

Ask in this order and stop at the first answer:

1. Does the change alter bytes on disk? If not, close it: no case.
2. Can the latest writer still write the past form through an option? Then build with the latest; record the option.
3. If not, can the latest reader still read it? Then an older writer builds it, and the latest can act as a second oracle.
4. If the latest cannot read it, the older writer both builds and describes the image.
5. Does a newer reader change the volume merely by mounting it? Then a mixed or migrated case exists, and the image from before that
   mount must be kept.

Option 2 is worth real effort: an option on current tools is far cheaper than an old driver.

**The ledger schema is fixed**; every decide brief carries it, and `lint-catalog.py` checks it. One row per change point:

```json
{"id": "EXT4-V-007", "change_key": "xattr entry hash: signedness of name bytes", "cases": ["EXT4-XATTR-010", "EXT4-XATTR-031"],
 "recorded_as": "older-driver", "driver_needed": "v6.1", "migration": "none",
 "pointers": ["<source:path:line@tag, or a commit>"], "notes": "changed at v6.2; <what changed, in prose>"}
```

| Field | Values |
|---|---|
| `recorded_as` | `none` (question 1), `latest-tools-option` (question 2, tool option), `latest-driver` (question 2, driver option), `older-driver` (questions 3 and 4) |
| `driver_needed` | `latest`, `none`, or the release (era) of the older writer |
| `migration` | `none`, `on-mount`, `on-first-write`, or `explicit: <command>` |

"Driver" in these fields is the format's reference writer (the kernel driver, the formatter, ...). No other fields and no other values; anything else goes in `notes`. Whether the latest writer can write or read the past form is
Phase 2's observation, not a ledger field. A row closed at question 1 has `recorded_as: "none"`,
`driver_needed: "none"`, and says in `notes` why the bytes are the same.

A change can give rise to more than the past form. Add each that applies as a case: the **past form**; a **mixed volume** (created by
the old writer, then written by the new); a **migrated volume** (keep before and after); an **interrupted migration**.

## Done means

- every change point has exactly one ledger row, and every live past-form case is named in one (a script checks both)
- `lint-catalog.py --done` reports nothing on `cases.jsonl` and `ledger.jsonl` (ledger schema and vocabulary above)
- `check-citations.py` finds every pointer in the new cases and ledger rows
- `driver.py status` shows no open unit, every fix unit passed `check-fix-scope.py`, and no record has an `open` entry

## Report

Update `catalog/<fs>/README.md` (conventions section 1; rewrite, never append): ledger rows under State, and under For the next phase the cut-off and who decided it; the checkpoints and what each covers; the older writers and tool
versions Phase 2 will have to build (and any build flags they need).
