---
name: corpus-build
description: Phase 2 of the disk format conformance corpus - turn the catalog into fixtures. Plan the fixtures (a base fixture of the format tool's defaults, topic fixtures for the options and states the defaults cannot hold, gap fixtures from the coverage report), build each through the logger with an allow-listed command set, tally it, record its view and dump with the official reader, checker and debug tool, replay its log, and regenerate every derived file from image and log, until every case is held in a fixture or on the not-covered list. Use this when asked to build, plan or rebuild test images or fixtures for a format; to decide which fixture a case belongs in or how many images are needed; to make an image with a dirty journal, crash state, orphan inodes or interrupted operation; to write or check a fixture's manifest, view, dump, tally or build record; to regenerate fixtures after a rules or format change; or when catalog cases are not yet held in any fixture.
---

# Build: from the catalog to fixtures

Phase 2 builds every case with the official programs on a running system, observes what the official reader and checker do, and
ships the result as fixtures. Its observation is where the corpus's facts are established; Phase 1's reading is a lead. It ends
when every case is held in a fixture or is on the not-covered list.

Input: `catalog/<catalog>/`, frozen (Phase 1 ends with `renumber.py`; conventions section 2).
Output: fixtures in `images/<catalog>/` ([../_shared/fixture.md](../_shared/fixture.md)), images in the image store; the checklist
`catalog/<catalog>/checklist.tsv` with its marks and the coverage report `catalog/<catalog>/coverage.md`; the case rules
`catalog/<catalog>/case-rules.tsv` and the generated fact list `facts.md`; `catalog/<catalog>/not-covered.md`; and the format's
skills: `corpus-<catalog>-setup` (the build machine, rerunnable, with a smoke test) and the build and observe scripts in
`.claude/skills/corpus-<catalog>/scripts/`.
Read [../_shared/conventions.md](../_shared/conventions.md) (section 4: the allow-list), [fixture.md](../_shared/fixture.md),
[../_shared/environments.md](../_shared/environments.md), the catalog's `rules.md` sections 3 to 5 and 8, and the format's own skills
(`corpus-ext4` and `corpus-ext4-setup` for ext4), which hold its scripts and what is particular to it.

## The catalog is a checklist

The catalog is frozen and read as a checklist: `checklist.py build --fs <catalog>` writes `catalog/<catalog>/checklist.tsv`, one row per case and
invariant with its rule, its home fixture (`home`: the fixture whose build log introduces the case), where it is contained and its
read and write marks (record-format section 2). Phase 2 runs no review rounds or audit waves and does not update the records; the
reader and checker words live in each fixture's observation and view. The tally (fixture.md section 8) says which cases each fixture
holds.

## 1. Plan the fixtures

### Where a case goes

Each catalog has one **base fixture** made with the format tool's defaults (ext4: `mkfs.ext4` with no `-O` or `-b` options beyond
the fixed label, UUID and hash seed). A case's home is the base fixture if the defaults can hold it. Otherwise its home is the
**topic fixture** for the option or state it needs: journal mode, encryption, casefold, bigalloc, inline data, a block size, an old
revision, a volume state. A topic fixture changes only what its topic needs from the defaults, and its build aims only at cases the
base cannot hold, so a failure there points at its topic. A case that needs several options together goes to the fixture of that
combination. Cases a fixture happens to hold besides its aimed ones are fine (the tally lists them) but are never aimed there. The
reason: a niche fixture full of generic cases is hard to debug, and a generic case aimed at a niche fixture hides whether the niche
or the case broke.

The kinds of fixtures:

- **Base and topic fixtures**: one per format-option set (the defaults, then each option or option set the defaults cannot hold),
  each dense: as many of its cases as the option set allows, in one image.
- **Volume-wide fixtures**: one per volume-wide state (a dirty journal, orphans, errors recorded, MMP), since a fixture holds exactly
  one state.
- **Gap fixtures**: one per form no fixture holds yet, from the coverage report (`checklist.py report` writes
  `catalog/<catalog>/coverage.md`, uncovered forms with a rule first).

The plan is a file of the catalog (ext4: `catalog/ext4/fixture-plan.tsv` and `fixture-plan.md`), naming cases by ID only. Images are as
large as their cases need, the smallest that holds them, at any apparent size, and sparse throughout: sparse raw work images on a
filesystem that keeps holes (WSL's ext4; XFS for a disk above its 16 TiB file limit), sparse copies, no full-size writes, and in the
store a dynamic VHDX whose unwritten blocks take no room (fixture.md section 1; the manifest hashes the VHDX file, never the disk
inside). A fixture that would put more than about 1 GiB of real data on disk is stopped and reported, unless the user has accepted
more for that fixture by name (ext4: `ext4-4k-largedir-huge`, `ext4-4k-verity-deep-tree` and the VERITY-021 and VERITY-022
fixtures).

**Unbuildable configurations.** A configuration that breaks a format rule is left out of the plan, each with a source line, after
checking where the limit lives:
- **our environment** (the VM kernel's config, tool versions, the image size). Fix it: 64 KiB ext4 blocks need the VM kernel's
  `TRANSPARENT_HUGEPAGE`.
- **the writer tools.** If only they refuse and a real reader accepts the state, a patched or tweaked writer is in scope.
- **the reference reader.** If no real reader accepts it, the state is out of scope (ext4's inode size above the block size: both
  mke2fs and the driver reject it).

Weigh the cost: build no elaborate tooling for a state no real system meets. When the balance is unclear, ask the user. A case whose
values need another setting to be valid pairs them in its variants: EXT4-INODE-005 pairs each inode size with a block size at least
as large.

Cases that need a very large volume (beyond 16 TiB or 2^32 blocks) are built at their full apparent size like any other, sparse;
only one whose real data would pass the limit above is captured with the format's metadata imaging tool instead (`e2image`,
`xfs_metadump`, `btrfs-image`), whose content claims then do not apply, as its readme says.

## 2. Build a fixture through the logger

A fixture is built freely, through the logger, with an allow-listed command set (conventions section 4), on the mounted volume and on
the unmounted image between mounts. The log is the recipe: every command runs through `fixture-log.py run` (`fixture-log.ps1` on
Windows) with `--case <ID>` on each step that aims to make a case, which becomes the entry's `cases_introduced`. A step the commands
do not show (a GUI action, work by hand, work moving to another machine) is a `note`. The build record is the one file of a fixture
that cannot be made again (fixture.md section 2); its paths are written with the placeholders (fixture.md section 11).

For ext4 a build is described by a design file `catalog/ext4/designs/<slug>.json` (`{"slug", "purpose", "configuration": {"size",
"format", "mount"}, "steps": [...]}`), and `build-design.sh <slug>` runs the whole flow (corpus-ext4). The format command sets every
option explicitly and pins the UUID and hash seed; size `auto` lets the build find the smallest image. Consecutive VM steps run in one
VM boot on the volume mounted at `$MOUNT`, host steps on the unmounted image between boots. Steps may run only the allow-list, plus
`$CONTENT` (the content generator) and `$FSOP` (`tools/corpus/common/fsop.py`: fs-verity, fscrypt, many files or links in one step).
Objects keep the `cases/<ID>/subject` layout.

**The build flow** (fixture.md section 5):

1. Build through the logger (`new-fixture.py`, then the format's build script). The finished image is written into the image store
   as a dynamic VHDX without the logger: storing it is not a build step, and the log ends with the last step that changes the image.
2. Tally the image (`tally.py fixture <slug>`) and confirm every case of the log's `cases_introduced` is held in the tally
   (`tally.py aimed <slug>`). When one is not, build again, up to three builds; then a `note` in the build record names what is still
   missing, and that case is left for a gap fixture.
3. Record the view, the dump, the tally, the manifest and the readme's facts: `regen-fixture.py <catalog> <slug>`, which runs the
   format's observe script (section 3).
4. Replay the log on a fresh image (`replay.py <slug>`): the rebuild must tally the same cases, else the build fails with the
   differing IDs. This shows the log is complete.
5. Every process validates each file it wrote once, at its end; `lint-fixture.py` on the fixture reports 0 problems.

Then a person (or the build worker) writes the readme's purpose under the generated facts paragraph. A rule that looks wrong is
reported, not worked around; the rules in `catalog/<catalog>/case-rules.tsv` are changed by the orchestrator, followed by `tally.py
rematch --all`.

Run each build in a clean environment and pin what can be pinned: UUID, hash seed, the format time, and the build VM's CPU count
(one CPU: block placement depends on the CPU a writer runs on). Two runs are not byte-identical (driver times, inode generations):
the stored image is the artefact and the build log its provenance. Pitfalls: sync before unmount (delayed allocation); push a
threshold well past its limit, since another configuration moves it; nothing mounts the image read-write after the build; an older
driver's image is hashed and copied before any newer driver sees it.

**States.** Reach unclean states by official means first: `dm-log-writes`, `dm-flakey`, a VM hard kill, the format's shutdown
control, the format tools' journal-writing commands, a Windows VM power-off or the cut-off copy in `tools/lab`; for the Linux
filesystems also a debugger break at the cut point a writer trace names, in the build VM (`vm-run.sh --gdb`, environments.md), or
a patched kernel build. Editing bytes is for `reader-only` cases and invariant breaks only.

**Multi-file fixtures.** A fixture of several files (a VHDX chain, an ext4 filesystem with an external journal device) lists each in
the manifest with its role; the tally walks each file whose role the catalog's tally reads (`TALLY_ROLES` in `tally_<catalog>.py`).

**Encrypted content.** A fixture with encrypted directories is observed without keys (the kernel's no-key names). A separate
`<slug>-unlocked` fixture shares its image by name, carries the keys file and is observed with the keys loaded: `unlock-fixture.py
<catalog> <slug>` starts it, a person writes the readme's purpose, and `regen-fixture.py` writes the rest. A case path is the name the
driver shows; where the dump tools show a different name, the view's path for the same object is used. When the original is
rebuilt, `new-fixture.py --rebuild` names its unlocked fixture: start that one again and regenerate it, since the image hash changes.

## 3. Observe

The format's observe script (run by `regen-fixture.py`) runs wherever the origin driver is and works on copies, hashing each image
before and after. The view, the reader run and the checker run each use a copy of their own (fixture.md section 7). It writes:

- the view `<slug>.view.jsonl` from the origin driver, loaded read-only (fixture.md section 4), with every value the driver reports
  for each entry and the volume, not only what today's cases need (rules-template section 8); plus `<slug>.replayed.view.jsonl` for a
  state fixture (the origin's own recovery on a copy) and `<slug>.latest.view.jsonl` for an older driver's image;
- the dump `<slug>.dump.txt`, the origin's own debug tool output, raw;
- the tally `<slug>.tally.json` (`tally.py`): every value the dump tools expose, as facts, parsed by the format's tally part only,
  and the cases the fixture holds;
- **the second oracle:** every value both the view and the tally's facts report (sizes, link counts, flags, extents, xattr names) is
  compared object by object number, and a difference goes in `disagreements`; it is investigated, never settled by picking one. A
  dump that contradicts its own raw value goes in `dump_self_inconsistent` with its cause, and the raw value is compared;
- the reader word (the open step and a read of each aimed subject, with the case's `reader_parameters` and `lookup` vectors) and the
  checker word from one repair run on a copy (`rules.md` section 3), by the tests of record-format section 7;
- the observation work file and the manifest, the index with the image hashes (fixture.md section 3).

A word that differs from Phase 1's in a packed fixture is fixture-wide (one reader mount, one checker run): it is diagnosed on an
isolated scratch fixture (never committed) before anything is concluded, and that fixture's words go in the case's `isolated` entry.

## 4. Regenerate and rematch

Every file of a fixture except the build log is derived from the image and the log:

- **Rules changed** (`case-rules.tsv`): `tally.py rematch --all` rewrites every tally's `cases` from its stored facts in seconds,
  without images, VM or dump tools; proofs and variants are kept. Lint reports a tally whose cases differ from what the current rules
  give (`rules-changed`).
- **A derived file's format or the facts changed** (a schema, the view, the tally part's parser): `regen-fixture.py <catalog>
  <slug>...` writes the tally, the view, the dump, the manifest, the keys file and the readme's facts again and validates them once.
- **The build record's format changed**: `migrate-build-log.py images/<catalog>` rewrites the build records, losslessly (each entry,
  with its placeholders put back, equals the old one); a record whose log does not say its old configuration is refused.

## 5. Verification of the set

`checklist.py build --fs <catalog>` and `checklist.py report --fs <catalog>` write the checklist and `catalog/<catalog>/coverage.md`: forms contained against forms
listed, by kind, origin, scope and area, and the uncovered forms, those with a rule first. Those are the next gap fixtures.
`verify-manifest.py images/<catalog>/*.manifest.json --images <store>/<catalog>` is how anyone checks a fixture set (size first, then
SHA-256). `lint-fixture.py images/<catalog>` reports 0 problems.

## Existing triggers and proofs

`catalog/<catalog>/triggers/<CASE-ID>.sh` and `proofs/<CASE-ID>.sh` exist for fixtures built per case. They are data of the fixtures
they built: the observe script runs a fixture's proofs where its build had them, and `compare.py` and `prove.py` judge only those
fixtures (fixture.md section 7). No new per-case trigger or proof script is written.

## Workers

You are the orchestrator (conventions section 0). You do not build images or read dumps yourself.

| Unit | Worker writes | When |
|---|---|---|
| Environment | the `corpus-<catalog>-setup` skill; the build and observe scripts in `corpus-<catalog>`; `rules.md` section 8 (the registry of the view's scoped keys); the format's tally part (`tally_<catalog>.py` with its `VOCABULARY`); the base fixture, end to end | once per format, first |
| Plan | the fixture plan: base, topic and volume-wide fixtures, each case's home by the placement rule | once, and again after the coverage report shows gaps |
| Fixture | one fixture through the build flow (section 2): its design or steps, the build, the readme's purpose | one worker per fixture, in parallel, up to what the build hosts take |
| Diagnosis | why a case aimed at a fixture is not held: a fixed step, or the case left for a gap fixture with the reason | one worker per failing case |

**The Environment unit builds the base fixture end to end.** For a new format the first fixture is where the build and observe
scripts, the tally part and the view schema are written, so it is one unit, not a split across workers: it builds the pinned
environment (environments.md), writes the scripts, writes the registry of `rules.md` section 8 (every value the driver exposes, each
with its source; rules-template section 8, "Record more values rather than fewer"), and builds the base fixture. Its scripts are what
every later unit runs. The user reviews its report (conventions section 0, "A format's first fixture") and ratifies the registry.

For NTFS and ReFS, `tools/lab` already has generators and an orchestrator. Extend them; do not build a second mechanism beside them.

## Done means

Every case is held in a fixture (its tally) or is in `not-covered.md` with its reason (could not build, needs hardware or a size we
cannot produce); `lint-fixture.py images/<catalog>` reports 0 problems; `verify-manifest.py` is clean; the checklist and the coverage
report are current. A person reviews `not-covered.md`.

Publishing ends Phase 2: `publish.py <catalog> --store DIR... --out DIR` compresses the files and writes each manifest's `published`
(commit the manifests), then `publish.py <catalog> --store DIR... --out DIR --upload` creates the releases and uploads the assets
(fixture.md section 1, "Releases"). The upload publishes: a person runs it, or a worker only with their explicit approval.

## Report

Fixtures built (base, topic, volume-wide, gap), cases held in a fixture out of cases in the catalog (`checklist.py report`), the
not-covered list, oracle disagreements and how each was resolved, and what each fixture worker learned that was not in the catalog.
Then rewrite State, Known gaps and For the next phase in `catalog/<catalog>/README.md` (conventions section 1).
