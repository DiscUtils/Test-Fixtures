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
| 3 | `corpus-build` | 2 Build | Fixtures: a base fixture of the format tool's defaults, topic, volume-wide and gap fixtures, each built through the logger, tallied, observed with the official programs and replayed until every case is held or not covered |
| 4 | `corpus-consume` | 3 Consume | Parser-side tests, deviation list |

**Per-catalog skills:** a catalog's own scripts and guidance live in skills named by the catalog, as many
as it needs, used beside the phase skills above whenever that format is worked on. Shared tools stay in `tools/corpus/common/`;
the triggers and proofs that exist in `catalog/<fs>/triggers/` and `proofs/` are data of the fixtures built with them.

| Skill | Catalog | Holds |
|---|---|---|
| `corpus-ext4` | ext4 | The plug-in the common tools load, the anchor and invariant extractors, keys and locators, Phase 2's prepare, build, observe and tally part, the build VM runtime (`scripts/vm/`), and the ext4 pitfalls |
| `corpus-ext4-setup` | ext4 | Recreates the ext4 build machine (WSL packages, e2fsprogs 1.47.4, the v7.3 VM kernel, `/opt/corpus`), rerunnable, with `smoke.sh` as the done check |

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
- [_shared/brief-template.md](_shared/brief-template.md): the text every worker brief starts from.
- [_shared/environments.md](_shared/environments.md): how to get an origin driver to run (the Linux VM in WSL, Windows VMs).

The shared tools the skills name are in `tools/corpus/common/`, listed in `tools/corpus/README.md`; a format's own scripts are in
its skill's `scripts/` folder.

## Starting on a new machine

Reproducing the corpus on another machine needs, roughly, the shape of the project (skills, scripts, ...); an agent there fixes
dependencies. This is that shape.

**Catalogs and their skills.** The skills, shared tools and catalogs are on `main`:

| Catalog | Skills |
|---|---|
| `catalog/ext4/` | `corpus-ext4`, `corpus-ext4-setup` |

**What lives outside the repository.**

- **The source cache:** `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` (on Windows `C:\Users\<user>\.cache\corpus-src\`),
  filled by `tools/corpus/common/fetch-sources.sh --fs <fs>` from `catalog/<fs>/sources.json`. It is shared by every catalog: a fetch
  only adds its catalog's paths to a checkout, never removes another's. Never committed; refetch it on a new machine.
- **The image store:** `images/<catalog>/` of the main checkout (or `$CORPUS_IMAGE_STORE`), git-ignored: the fixtures' images,
  never committed. A fixture's manifest, readme and build log are in git; its images and its view, tally and dump are published
  zstd-compressed as release assets. They are rebuilt from the build log, or fetched or copied from another machine, and
  checked with `verify-manifest.py`.
- **`/opt/corpus`** in WSL (ext4): the pinned e2fsprogs, the VM kernels, the VM runtime in `vm/`, and `env.tsv` with the versions
  the build scripts read; plus `/job` in the WSL root. Made by `corpus-ext4-setup`.
- **Python packages:** `tools/corpus/requirements.txt` (`tools/corpus/README.md`, "Setting up a fresh machine"); `jsonschema` is
  what validates the sidecars against `schemas/`.

**The order.**

1. Check out the catalog's branch; install Python and the requirements.
2. **Setup:** run the catalog's setup skill (`corpus-ext4-setup` for ext4: fetch the sources, the packages and e2fsprogs, the
   kernel, the VM runtime). Every download is named to the user and approved first.
3. **Smoke test:** the setup skill's done check (`smoke.sh` for ext4) passes. Nothing is built before it does.
4. **The catalog's skills:** `corpus-pipeline` says which phase and skill come next; use the catalog's own skill (`corpus-ext4`)
  beside it for the format's scripts and particulars.

Phase 1 needs only steps 1 and the fetch of step 2; the build machine is for Phase 2.
