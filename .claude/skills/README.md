# Corpus skills

Skills for building a disk format conformance corpus: disk images written by the format's own programs, each with an independent
description of what it holds. The design is in [DESIGN.md](../../DESIGN.md); read it once before using these.

Start with `corpus-pipeline`: it is the main skill. It holds the phases as designed and names the next skill to run.

| Order | Skill | Phase | Produces |
|---|---|---|---|
| 0 | `corpus-pipeline` | Main skill | The phases, where a format stands, and which skill to run next |
| 1 | `corpus-discover` | 1 Discover | Scenario catalog: cases with build recipes, the variation table, anchor mapping |
| 2 | `corpus-version-survey` | 1 Discover | Version ledger, and the past forms with the older writer that builds each |
| 2b | `corpus-invariants` | 1 Discover | Failure scenarios: the rules structures obey, the exact edit that breaks each, the expected reader and checker result |
| 2c | `corpus-audit` | 1 Discover | Waves of independent auditors attacking the catalog from the sources, and the sampled audit of a round of changes |
| 2d | `corpus-unit` | 1 Discover | The method of one worker unit: the common rules, a file per unit kind, the run-facts template; workers invoke it, the orchestrator does not |
| 3 | `corpus-build` | 2 Build | Fixtures: a base fixture of the format tool's defaults, topic, volume-wide and gap fixtures, each built through the logger, tallied, observed with the official programs and replayed until every case is held or not covered |
| 4 | `corpus-consume` | 3 Consume | Parser-side tests, deviation list |

**Per-catalog skills:** a catalog's own scripts and guidance live in skills named by the catalog, as many
as it needs, used beside the phase skills above whenever that format is worked on. Shared tools stay in `tools/corpus/common/`;
the triggers and proofs that exist in `catalog/<fs>/triggers/` and `proofs/` are data of the fixtures built with them.

| Skill | Catalog | Holds |
|---|---|---|
| `corpus-<fs>` (`corpus-ext4`, `corpus-fat`, ...) | its own, on its branch | The plug-in the common tools load, the anchor and invariant extractors, keys and locators, the Phase 2 engine's plug-in (`phase2.py`), and the format's pitfalls |
| `corpus-base-setup` | every Linux format | The base of the build machine (WSL packages, the v7.3 VM kernel, the build VM runtime in `scripts/vm/`, `/opt/corpus`) and ext4's tools (e2fsprogs 1.47.4 and older ones), rerunnable, with `smoke.sh` as the done check |
| `corpus-host-setup` | FAT, SquashFS, UDF, XFS, LVM2, btrfs, exFAT, ISO 9660 | The all-filesystem 7.3 kernel (btrfs, exFAT: the 7.3-btrfs one), the pinned tools in `/opt/corpus/tools`, `env-<fs>.tsv`, with a smoke test per format; on top of `corpus-base-setup` |

## Branches

One branch holds what every corpus uses, and each corpus has a branch of its own on top of it:

| Branch | Adds |
|---|---|
| `corpus-shared` | The skills above, `tools/corpus/`, `schemas/`, `docs/`, DESIGN.md |
| `corpus-<fs>`, from `corpus-shared` | `catalog/<fs>/`, `images/<fs>/`, `.claude/skills/corpus-<fs>/`, and scripts of that format alone: `tools/corpus/<fs>/`, `tools/corpus/common/tally_<fs>.py` and its helpers, with their tests |

- `expect.py` and the two setup skills know every format and stay shared.
- A corpus branch only adds files. A change to a shared file, whichever corpus needs it, is committed on `corpus-shared` and merged from there into every corpus branch.
- Corpus branches are never merged into each other, nor into `corpus-shared`.
- Some shared tests use ext4 as their example format. Where ext4 is not checked out they say `SKIPPED`, so a change to the shared scripts is also tested on `corpus-ext4` before it counts as tested.

**Phase 1 discovers, Phase 2 builds** and observes the official programs on a running system, which is where the corpus's facts are
established. The goal of Phase 1 and its limit are at the top of [_shared/conventions.md](_shared/conventions.md).

Shared reference material, read by several skills:

- [_shared/conventions.md](_shared/conventions.md): the goal, roles, running the queue and the review pipeline, repository layout,
  IDs, where cases come from, script contracts, the default scope of Phase 1.
- [_shared/record-format.md](_shared/record-format.md): the one source for the case and invariant records, their vocabulary with
  the test for each value, placement, writers, what Phase 2 observes, the variation table and the pre-flight known questions;
  versioned, with a change log.
- [_shared/fixture.md](_shared/fixture.md): the fixture, Phase 2's product: names, files, manifest, view line schema, build
  record, tally, readme, unlocked fixtures, field names and placeholders; with `fixture-template/`. The sidecar schemas are in
  `schemas/` at the top of the repository.
- [_shared/rules-template.md](_shared/rules-template.md): the start of each run's frozen rules file: only the format-specific
  sections (writers, checker verdict mapping, key mapping, reference kinds, objects and granularity).
- [_shared/glossary.md](_shared/glossary.md): the corpus's words outside the record.
- [_shared/brief-template.md](_shared/brief-template.md): how the orchestrator writes a unit brief (a reference to a `corpus-unit` kind), run-facts and lessons.
- [_shared/environments.md](_shared/environments.md): how to get an origin driver to run (the Linux VM in WSL, Windows VMs).

The shared tools the skills name are in `tools/corpus/common/`, listed in `tools/corpus/README.md`; a format's own scripts are in
its skill's `scripts/` folder.

## Starting on a new machine

Reproducing the corpus on another machine needs, roughly, the shape of the project (skills, scripts, ...); an agent there fixes
dependencies. This is that shape.

**Catalogs and their skills.** Catalog `catalog/<fs>/` goes with the skills `corpus-<fs>`, `corpus-base-setup` and, for all but ext4, `corpus-host-setup` (section "Branches").

**What lives outside the repository.**

- **The source cache:** `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` (on Windows `C:\Users\<user>\.cache\corpus-src\`),
  filled by `tools/corpus/common/fetch-sources.sh --fs <fs>` from `catalog/<fs>/sources.json`. It is shared by every catalog: a fetch
  only adds its catalog's paths to a checkout, never removes another's. Never committed; refetch it on a new machine.
- **The image store:** `images/<catalog>/` of the main checkout (or `$CORPUS_IMAGE_STORE`), git-ignored: the fixtures' images,
  never committed. A fixture's manifest, readme and build log are in git; its images and its view, tally and dump are published
  zstd-compressed as release assets. They are rebuilt from the build log, or fetched or copied from another machine, and
  checked with `verify-manifest.py`.
- **`/opt/corpus`** in WSL: the pinned e2fsprogs, the VM kernels, the VM runtime in `vm/`, and `env.tsv` with the versions
  the build scripts read; plus `/job` in the WSL root. Made by `corpus-base-setup`.
- **Python packages:** `tools/corpus/requirements.txt` (`tools/corpus/README.md`, "Setting up a fresh machine"); `jsonschema` is
  what validates the sidecars against `schemas/`.

**The order.**

1. Check out the catalog's branch; install Python and the requirements.
2. **Setup:** run `corpus-base-setup` (fetch the sources, the packages and e2fsprogs, the kernel, the VM runtime), then
   `corpus-host-setup` for any format but ext4. Downloads within the standing approval (conventions, "Sources") need no question; any other is named to the user and approved first.
3. **Smoke test:** the setup skill's done check (its `smoke.sh`) passes. Nothing is built before it does.
4. **The catalog's skills:** `corpus-pipeline` says which phase and skill come next; use the catalog's own skill (`corpus-<fs>`)
  beside it for the format's scripts and particulars.

Phase 1 needs step 1, the fetch of step 2 and the format's own tools (corpus-discover step 2c); the rest of the build machine is for Phase 2.
