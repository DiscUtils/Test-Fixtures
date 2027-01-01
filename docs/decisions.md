# Skill improvement ledger

Issues found while running the `corpus-*` skills for real, and the change each one suggests. One entry per issue; newest last.
Entries are observations from watching sessions. The status column says whether a change has reached the skills.

Commit ids in this file are those of the working branches the corpus was made on (December 2026). Those branches were put together into a few commits per branch (SI-130), so the ids are not in this history.
`corpus-ext4-setup` and `corpus-ext4/scripts/vm/` in older entries are `corpus-base-setup` and its `scripts/vm/` today.

Status values: `open` (not applied), `decided` (user decision recorded, not yet applied), `deferred` (decided to wait), `superseded` (a later decision replaced it), `partly applied`, `applied` (skill changed, commit noted), `rejected` (with reason).

| ID | Skill | Issue | Status |
|---|---|---|---|
| SI-001 | corpus-discover, conventions | Pinned source checkouts live in a temp folder | applied (59940d7, 2877c80) |
| SI-002 | corpus-discover | No list of which source paths to fetch | applied (2877c80) |
| SI-003 | corpus-discover | No default rule for choosing the pins | applied (2877c80) |
| SI-004 | environments, corpus-prove-case | Installed format tools differ from the pinned version | applied (2877c80); revised 2026-12-12 |
| SI-005 | corpus-discover | Version-dependent findings only go into the final report | applied (454d628, 2877c80) |
| SI-006 | corpus-discover | No guidance on agent models or parallelism | applied (8f05568) |
| SI-007 | repository | "Phase 1" cannot be found from `main` | applied (2877c80) |
| SI-008 | corpus-discover | Regex anchor extractor silently misses struct fields | applied (2877c80) |
| SI-009 | all skills | No orchestrator/worker split: the main session does worker jobs itself | applied (8f05568, 59940d7, a79b5ef) |
| SI-010 | conventions (case record), corpus-discover, corpus-plan | No way to say a case needs one image per value of a volume-wide setting | applied (454d628) |
| SI-011 | corpus-discover, conventions | Version claims written from recall with only a general citation | applied (454d628) |
| SI-012 | conventions, corpus-discover, corpus-pipeline | Phase 1 output is full of maybes | applied (e528606), revised (2877c80) |
| SI-013 | corpus-discover (step 3, merge) | Parallel areas duplicate shared topics and guess each other's IDs | applied (2877c80) |
| SI-014 | corpus-discover, corpus-version-survey, DESIGN | Phase 1 researches one pinned version, but the format is a history | applied (aaab39a) |
| SI-015 | corpus-pipeline, corpus-version-survey | Orchestrator settles a person's decision itself when the question goes unanswered | applied (99e04d8) |
| SI-016 | environments, corpus-discover (step 2) | Tool prerequisites unlisted; orchestrator installs them itself | applied (9cd257d) |
| SI-017 | corpus-discover (step 1 paths, coverage rule) | "Pin broadly" plus "read every file" makes coverage expensive | applied (95cd98f) |
| SI-018 | conventions (case record), lint | `requires`/`excludes` written as free text, so Phase 2 cannot pack by script | applied (9cd6256) |
| SI-019 | conventions (layout, section 0), all skills | Phase 1 leaves ~150 files: work files and briefs mixed with the output | applied (9cd257d) |
| SI-020 | corpus-discover (step 6a) | No rule for test suites: nearly all e2fsprogs test directories go to full reading | applied (5ce91e4), via SI-021 |
| SI-021 | new skill corpus-invariants, conventions, DESIGN | No place for failure cases (corrupt volumes, strict vs lenient) | applied (5ce91e4) |
| SI-022 | corpus-discover (step 2), corpus-invariants (step 1), conventions section 5 | Whole-tree libclang scan never finishes; worker fills in guessed names | applied (9cd257d) |
| SI-023 | corpus-version-survey (steps 2-3) | Every `since` counted as a change point, so checkpoints approach one release each | applied (11337a0) |
| SI-024 | corpus-invariants (strict and lenient) | Class rule does not cover checks that only fire on write paths | applied (9cd257d); revised 2026-12-12 |
| SI-025 | _shared/conventions (section 0, workers) | A worker cleared the shared output folder other workers write to | applied (9cd257d) |
| SI-026 | conventions (`since`, `written_by`), corpus-discover | No definition of a "writer", so `since` means different things in different cases | retired (2026-12-12, SI-060/SI-071) |
| SI-027 | conventions (status), corpus-discover, corpus-invariants | No rule for where a form goes: feature case, invariant, or retired | applied (9cd257d) |
| SI-028 | conventions (case record) | `written_by` holds one range and is mostly left empty | applied (9cd257d) |
| SI-029 | corpus-version-survey (steps 2, 5) | Ledger rows are per change point and tag, not per change | applied (9cd257d) |
| SI-030 | corpus-discover (step 1 paths), conventions section 5 | Citations need files outside the pinned paths, and nothing says how to add them | applied (9cd257d) |
| SI-031 | corpus-discover (step 2), corpus-version-survey (step 4) | Extractors written against "now" fail at older tags | applied (9cd257d) |
| SI-032 | corpus-version-survey (steps 1, 3) | Stable back-ports and point releases between checkpoints are out of view | applied (9cd257d) |
| SI-033 | conventions (layout), all skills | Which scripts are kept, and they must run on another machine | applied (9cd257d) |
| SI-034 | conventions section 5, all skills, lint | Gaps pass silently: guesses, empty fields and "not found" look like results | applied (9cd257d) |
| SI-035 | conventions section 0 and 5, every skill's steps and Done means | No required review: second-reader checks were improvised by the session | superseded (SI-056, SI-082, SI-100) |
| SI-036 | conventions section 0, corpus-pipeline | Model split not explicit: orchestrator model unnamed, dispatches could inherit Opus | applied (69f2da6); revised 2026-12-12 |
| SI-037 | conventions, corpus-invariants, corpus-discover, corpus-version-survey, common scripts | Record shapes and checks assume an open-source Linux driver with git history | applied (0a147fd) |
| SI-038 | conventions section 3, corpus-discover | debugfs's ordinary commands are not covered by the definition of a writer | reversed (ext4 rules version 3: debugging tools are never writers) |
| SI-039 | conventions section 3 | No rule for a form first written by an unofficial tool and then kept by the official driver | applied (db57f73 + fix round) |
| SI-040 | corpus-discover (step 1), conventions section 3 | The predecessor driver is a writer but not in the source paths | applied (db57f73 + fix round) |
| SI-041 | corpus-discover (step 1) | The source path list is found one missing header at a time | applied (db57f73 + fix round) |
| SI-042 | corpus-discover (step 2), corpus-version-survey (step 4) | Extractors that fail loudly at old tags have no way to say "did not exist then" | applied (db57f73 + fix round) |
| SI-043 | corpus-discover (step 2), check-citations | Anchor-list line numbers are not checked | superseded (SI-083) |
| SI-044 | corpus-discover (step 3, merge) | No scheme for references between research areas | applied (db57f73 + fix round) |
| SI-045 | corpus-discover (step 5), scripts | The anchor-map key is too coarse | applied (db57f73 + fix round) |
| SI-046 | brief template, conventions section 0 | A worker deleted a file it did not create | applied (7f14343) |
| SI-047 | conventions section 1, merge scripts | Merge scripts fail on Windows when the target file is open | applied (7f14343) |
| SI-048 | conventions section 0, corpus-pipeline | No budget pacing or orchestrator state file | applied (7f14343) |
| SI-049 | corpus-discover (coverage), brief template | Worker coverage records are lost when a worker's context is compacted | applied (7f14343) |
| SI-050 | conventions section 0, brief template | A finished worker re-sends its report | applied (7f14343) |
| SI-051 | conventions section 1, corpus-discover, corpus-version-survey, corpus-invariants, brief template | Closed-driver Phase 1 read the session's own machine as a source | applied (e2efa86); revised 2026-12-12 |
| SI-052 | conventions section 0, brief template | A worker ran a program that needs elevation, prompting the user | applied (e2efa86); revised 2026-12-12 |
| SI-053 | corpus-discover (step 1) | Phase 1 does not start by naming the authoritative source of the format | applied (9ff33cb) |
| SI-054 | conventions section 1 (sources) | A specification's errata and revisions were treated as separate sources | applied (9ff33cb) |
| SI-055 | conventions sections 3 and 5, corpus-invariants, lint | Closed-driver behaviour only observation can show would block Done | applied (9ff33cb) |
| SI-056 | conventions section 0, corpus-pipeline, brief template, review packets | The 1% review rule cannot be met, and redos do not converge | applied (db57f73 + fix round) |
| SI-057 | tools/corpus/common/check-citations.py, ext4 since_recheck.py, conventions section 1 (kept scripts) | The checks start one git process per citation | partly applied (f4a3946) |
| SI-058 | conventions section 0 ("Review rounds"), corpus-pipeline | The catalog's correctness is never measured | revised 2026-12-12: calibration to run once |
| SI-059 | conventions section 3, corpus-discover (new step 2b), lint; tooling | Models write fields a script can derive | superseded (SI-083) |
| SI-060 | corpus-pipeline, corpus-discover (new step 0), new _shared/rules-template.md | Scope rules are decided mid-run | applied (db57f73 + fix round) |
| SI-061 | corpus-discover (steps 3-5), corpus-invariants (step 2) | Enumeration and elaboration are one step | applied (db57f73 + fix round) |
| SI-062 | conventions section 3 ("Where a form goes", retirement), corpus-discover, corpus-invariants | The catalog transcribes the sources but does not ask what a reader gets wrong | applied (db57f73 + fix round) |
| SI-063 | tools/corpus/common/check-citations.py | check-citations passes things it should not | superseded (SI-083) |
| SI-064 | tools/corpus/common/lint-catalog.py | lint-catalog has vacuous and missing checks | superseded (SI-083) |
| SI-065 | new tools/corpus/common/check-support.py, conventions section 3; SI-056 direction 3 | Nothing checks that the quote supports the claim | superseded (SI-083) |
| SI-066 | tools/corpus/common/, conventions section 1 | The ext4 orchestrator's gates are not shared tools | applied (db57f73 + fix round) |
| SI-067 | corpus-discover (step 2), corpus-invariants, corpus-version-survey | Spec-only formats have no mechanical anchors or dating | superseded (SI-083) |
| SI-068 | conventions section 0, corpus-pipeline | The orchestrator runs the queue in its own context | applied (db57f73 + fix round) |
| SI-069 | conventions section 0, _shared/brief-template.md | Unit size and machine load are not managed | applied (db57f73 + fix round) |
| SI-070 | conventions section 4 (trigger, proof, subject/control), corpus-describe sections 2-5, case applies_to | Phases 2-4 assume a mountable file tree | revised 2026-12-12 (decided for image formats); corpus-describe retired by SI-103, the container view is in fixture.md |
| SI-071 | conventions section 3 ("Writers", "Where a form goes"), corpus-discover step 1 | "One official driver" does not fit formats with peer writers or no origin | applied (db57f73 + fix round) |
| SI-072 | corpus-build section 2, DESIGN ("Deterministic file content") | Seeded random file content defeats compression, dedup and zero detection | deferred; now corpus-build section 3 (SI-103) |
| SI-073 | corpus-discover step 1, conventions (basis) | No authority class for reverse-engineered formats | applied (db57f73 + fix round) |
| SI-074 | _shared/environments.md, conventions section 4, corpus-describe section 3 | Oracles and environments exist only for Linux and Windows filesystems | revised 2026-12-12 (decided for image formats); oracles now the observe script, view and dump (SI-103) |
| SI-075 | case requires, plan.json, dataset layout, corpus-describe | Layers, views and multi-file images cannot be expressed | applied (db57f73 + fix round); superseded by SI-103 (image roles and views in fixture.md) |
| SI-076 | conventions section 4, corpus-plan, corpus-build section 4 | Mastered and read-only formats have no trigger model | deferred; corpus-plan merged into corpus-build (SI-103) |
| SI-077 | conventions (since, written_by, version_signal), corpus-version-survey | Versions assume release tags or OS builds | applied (db57f73 + fix round) |
| SI-078 | corpus-invariants (actions, Done), lint-catalog.py action lists | The invariant vocabulary assumes mount plus fsck | applied (db57f73 + fix round) |
| SI-079 | plan.json format, corpus-describe volume record, DESIGN schema | Device and reader parameters are missing | applied (db57f73 + fix round); plan.json and the volume record superseded by SI-103 (packing, view volume line) |
| SI-080 | conventions section 2 (IDs per <FS>), corpus-prove-case, review rounds | No rule for format families and shared sub-catalogs | applied (db57f73 + fix round) |
| SI-081 | corpus-discover (step 1 sources, coverage step), corpus-version-survey (step 5 brief) | The coverage and ledger steps spend work a rule could save | applied (db57f73 + fix round) |
| SI-082 | conventions section 0 ("Review rounds"), corpus-pipeline, all Phase 1 skills ("Done means") | Review, settle and fix loop on every new output, so the run has no end | applied (db57f73 + fix round); revised 2026-12-12 |
| SI-083 | DESIGN, corpus-pipeline (main skill), all Phase 1 skills, conventions, common tools | Phase 1 tries to prove every claim instead of discovering cases | applied (db57f73 + fix round) |
| SI-084 | conventions (anchor lists, where a form goes), corpus-discover (anchors, mapping, coverage), unmapped-anchors | Tool options are treated as a source of cases instead of build recipes | applied (db57f73 + fix round) |
| SI-085 | corpus-pipeline (main skill), conventions, corpus-discover (reader-driven step, Done means), review | No completeness criterion for the case set | applied (db57f73 + fix round) |
| SI-086 | conventions section 3 ("How to read the table when the programs disagree"), rules-template section 3 | Placement is ambiguous when reader and checker disagree | applied (2026-12-08) |
| SI-087 | corpus-discover and corpus-invariants ("Done means"), find-dups.py | Duplicates across areas are never decided | open |
| SI-088 | tools/corpus/common/variation.py | variation.py reads unit folders as objects and checks work rows, not the catalog | open |
| SI-089 | corpus-pipeline, driver.py, brief-template | Orchestrators hand-edit driver state, settle disputes in extra rounds, and cannot write report.md as subagents | open |
| SI-090 | corpus-pipeline (Phase 2 idea) | No objective measure of Phase 1 completeness | deferred (idea, noted in corpus-pipeline); revised 2026-12-12 |
| SI-091 | corpus-discover (anchors, on-disk lists) | Anchor lists give field layouts but not how to find each structure | deferred (idea); revised 2026-12-12 |
| SI-092 | conventions (retired_reason), lint-catalog.py, set-open.py, spec-anchors | Tools cannot record an invariant moved to a case or clear an open entry | open |
| SI-093 | conventions sections 1, 2 and 7; corpus-discover, corpus-invariants, corpus-version-survey, corpus-pipeline "Report" | Phase 1 leaves no entrypoint, no "done" line, and a report that reads as a log | applied (README is the catalog's one living document) |
| SI-094 | conventions sections 1 and 3; Phase 1 skills; templates; common tools | The catalog commits work files and nests folders it does not need | applied (flat `catalog/<fs>/`); revised 2026-12-12 |
| SI-095 | conventions sections 0 and 3; Phase 1 skills; `union.py`, `find-dups.py`, `driver.py`, `merge.py`, `packets.py` and other common tools | The corpus tools scale badly and the driver can lose a write | applied |
| SI-096 | new corpus-audit; corpus-pipeline; corpus-discover ("Done means"); conventions section 0; audit tools | Nothing measures whether the catalog is true, and nobody can read it all | applied; revised 2026-12-12 (wave limit) |
| SI-097 | corpus-discover (new step 4b), conventions (layout), rules-template (build recipe), corpus-audit (error table, targeted wave, briefs), audit-seed.py | Builds are written from what an option is for, not from what the tool's code does | both pilots ran; revised 2026-12-12 |
| SI-098 | corpus-audit (step 6), corpus-discover (step 4b), `sibling-scan.py`, fix-brief | A fix reaches the record judged, not its siblings | applied (`sibling-scan.py` after each merged wave) |
| SI-099 | corpus-audit (idea) | Does the process beat blind scenarios? | open; revised 2026-12-12: baseline to run now |
| SI-100 | corpus-discover, conventions section 0, packets.py, driver.py, wave.py | Speed up the pipeline for the next filesystem | applied (c45c9f4, 62ed0cf); revised 2026-12-12 |
| SI-101 | new _shared/record-format.md; conventions section 3, glossary, rules-template, brief-template, corpus-discover (pre-flight), corpus-invariants, corpus-prove-case, corpus-plan, corpus-version-survey, corpus-audit briefs; lint-catalog.py, packets.py | The record format is spread over three files that disagree, and 18 record questions had no ruling | applied (skills staged; tools 7f23ebc; catalog fix pass pending) |
| SI-103 | DESIGN; corpus-build (merged from corpus-plan, corpus-build, corpus-prove-case, corpus-describe, which are retired); corpus-pipeline, corpus-consume, conventions, glossary, environments, record-format (version 3), rules-template; new _shared/fixture.md, fixture.schema.json, fixture-template/; renumber.py, new-fixture.py, fixture-log.py/.ps1, lint-fixture.py, compare.py | Phase 2 and Phase 3 are separate, images have no defined product, and retired IDs stay forever | applied (skills staged in skills-edit5; tools and DESIGN committed) |
| SI-104 | conventions section 0, brief-template, corpus-discover (2c, step 3, Review), corpus-invariants, corpus-version-survey, corpus-pipeline, corpus-audit (SKILL, auditor and judge briefs); new .claude/agents/corpus-worker.md, corpus-judge.md; new dispatch.py; wave.py, audit-seed.py, packets.py, driver.py | Attempt 2 on ext4 cost about 5,800 units; a rerun on today's skills would cost about 2,800, and this aims at half that | applied (tools ca958fc, aefe4fd; skill text with this commit) |
| SI-105 | corpus-build; fixture.md, fixture.schema.json, fixture-template; conventions sections 0 and 4; environments; record-format (version 4); rules-template section 8; README; DESIGN; content.py (from ext4-attempt-2), fixture-log.py/.ps1, compare.py, lint-fixture.py, fixturelib.py, new prove.py, new pack.py | The first ext4 fixture (ext4-4k-pilot) met 24 skill and spec problems; the ext4 environment moves to a QEMU/KVM VM | applied, 2 items open (skill text staged in skills-edit6; tools e349fbf, DESIGN c1a93ba) |
| SI-106 | new corpus-ext4, corpus-ext4-setup, corpus-vhdx; README (Starting on a new machine); conventions sections 1 and 4; environments; record-format section 2; corpus-build, corpus-discover, corpus-invariants; DESIGN; tools/corpus/README; gitrel.py, prove.py, lint-catalog.py (record format 5) | Format scripts lived in `tools/corpus/<fs>/` on the catalog branches only, and the ext4 build machine was set up by hand | applied (this commit); the catalog branches follow after merging |

---

## SI-001: Pinned source checkouts live in a temp folder

**Skill:** corpus-discover (step 1, step 2), `_shared/conventions.md`
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The session cloned the pinned kernel into its own session scratchpad
(`%TEMP%\claude\...\scratchpad\src\linux`) and is writing the anchor scripts against that path. The skill says where `sources.json`
goes but not where the source trees themselves live.

**Why it matters.** The anchor scripts are meant to be rerun on a newer version ("Rerunning", step 1). A script that points into a
deleted temp folder cannot be rerun, and another agent or person cannot reproduce the anchor lists.

**Proposed change.**
- Add `tools/corpus/<fs>/fetch-sources.sh` to the layout: it reads `sources.json` and fetches each pinned source into a cache outside
  the repository, `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>`.
- Anchor scripts take the source root as their first argument and never contain an absolute path.
- Record in `sources.json` the commit hash each tag resolved to, so a moved tag is detected.

**Applied, in part (59940d7).** corpus-discover step 1 now has a worker write `tools/corpus/<fs>/fetch-sources.sh`, which fetches into `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` and records resolved commits; briefs and scripts refer to the cache path. Not yet done: the `sources.json` field for resolved commits, and the layout entry in the conventions.

**Applied in full (2877c80).** Conventions section 1 lists `fetch-sources.sh` and `env/` in the layout, says source trees live only in the cache, and gives the `sources.json` entry format with the resolved `commit`.

## SI-002: No list of which source paths to fetch

**Skill:** corpus-discover (step 1, step 2)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The session did a sparse clone of the kernel and took three attempts to get the right paths. Cone-mode sparse checkout
rejected a single header (`include/linux/jbd2.h`), and after switching modes the `include/` headers were still missing.

**Why it matters.** Time lost on every filesystem and every rerun, and a risk that an anchor list silently misses a header that was
never fetched (for example uapi ioctl definitions).

**Proposed change.**
- Per filesystem, a `references/<fs>-sources.md` (or a `paths` list in `sources.json`) naming the source paths that matter. For ext4:
  `fs/ext4/`, `fs/jbd2/`, `include/linux/jbd2.h`, `include/uapi/linux/fs.h`, `include/uapi/linux/fscrypt.h`,
  `include/uapi/linux/fsverity.h`, `fs/crypto/`, `fs/verity/`, `fs/unicode/`, `Documentation/filesystems/ext4/`; e2fsprogs
  `lib/ext2fs/ext2_fs.h`, `lib/ext2fs/kernel-jbd.h`, `misc/mke2fs.c`, `misc/tune2fs.c`, `misc/mke2fs.conf.in`.
- Give the fetch command in `fetch-sources.sh`: `git clone --depth 1 --branch <tag> --filter=blob:none --sparse`, then
  `git sparse-checkout set --no-cone <paths>`.
- Each anchor script fails loudly when an input file is missing, instead of producing a short list.

**Applied (2877c80).** Each `sources.json` entry has `paths`; discover step 1 says what kinds of path to include, gives the ext4 list, and the `--no-cone` sparse fetch; `fetch-sources.sh` fails on a missing path.

## SI-003: No default rule for choosing the pins

**Skill:** corpus-discover (step 1)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The session stopped to ask which kernel tag to pin (newest release or an LTS kernel). The user chose the newest release,
v7.3, with e2fsprogs 1.47.4.

**Why it matters.** It's a reasonable question, but the design already says "latest is the default", so the skill should apply that
and only ask when there is a reason to deviate.

**Proposed change.** State the default in step 1: the newest non-rc release tag of the driver, the newest release of the format tools,
and the documentation at the same tag as the driver. Ask only when the user has said otherwise or when the newest release is less than
a week old.

**Applied (2877c80).** Discover step 1 states the default pins (newest non-rc driver tag, newest tools release, docs at the driver tag) and when to ask.

## SI-004: Installed format tools differ from the pinned version

**Skill:** `_shared/environments.md`, corpus-prove-case, corpus-build
**Run:** ext4 phase 1, 4 December 2026

**Observed.** WSL Ubuntu has e2fsprogs 1.47.0 and kernel 6.6.114.1-microsoft-standard-WSL2. The catalog is pinned to e2fsprogs
1.47.4 and kernel v7.3.

**Why it matters.** Phase 1 only reads source, so it is unaffected. But `corpus-prove-case` will run the installed `mkfs.ext4` and
`debugfs`, and mount on the WSL kernel, so a case cited against v7.3 is proven on 6.6. A difference in defaults or behaviour would
show up as a puzzling "could not trigger".

**Proposed change.**
- `environments.md`: say that proving and building use the pinned versions. Build e2fsprogs from the pinned tag (it builds in
  minutes), and use LKL or a QEMU VM on the pinned kernel when the host kernel differs.
- `corpus-prove-case`: before the loop, record the actual kernel and tools versions, and stop to ask if they differ from
  `sources.json`.

**Seen again (22:17).** Before proving, the orchestrator stopped and asked the user which environment to use, because WSL runs
kernel 6.6.114 and the pin is v7.3 (options: QEMU with a v7.3 build, WSL 6.6, LKL). The skills give no default, so the session waited
on a question the skills could have answered: prove on the pinned driver, which means building it and booting it under QEMU or
virtme-ng, and use the host kernel only for cases its version is recorded as covering. Proposed: state that default in
`_shared/environments.md` and corpus-prove-case, with one worker that sets the environment up before the per-case workers start.

**Applied (2877c80), per the user's answer:** no single route is prescribed; get as close to the pinned origin driver as possible and record what ran. `environments.md` now says so, adds building the format tools from the pinned tag and LKL built from the pinned kernel tag, and gives ext4 as WSL plus LKL (QEMU only where a whole kernel is needed). One worker sets up `tools/corpus/<fs>/env/` before proving; corpus-prove-case says not to ask the user to pick a route.

**Revised 2026-12-12 (user, after Fable's review):** one pinned environment per format, named in `sources.json` (`environment`) at
pre-flight. A record may deviate and says so in `how` after `Host:`.

## SI-005: Version-dependent findings only go into the final report

**Skill:** corpus-discover (step 3, report), corpus-version-survey
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The user asked the session to "track items that are version dependent so we can create test scenarios when that
matters". The discover skill only says to mention ledger candidates in the final report; the case record has `since` and
`version_signal`, but the skill does not ask for them to be filled during research.

**Why it matters.** Research agents see the version history while reading the source (a flag's introducing release, a "since" note in
the docs, a compat shim). If it is not written down then, the version survey has to rediscover it.

**Proposed change.**
- In step 3, ask research agents to fill `since` and `version_signal` whenever the source shows them, and to note compatibility code
  (old-format readers, migrations, deprecated options).
- Have discover append each such item to `catalog/<fs>/ledger-candidates.jsonl` (case ID, what changed, evidence). The version survey
  starts from that file.

**Partly applied (454d628).** `ledger-candidates.jsonl` now exists in the conventions and discover, for unverified version claims. Still open: asking research workers to record every version-dependent item they see (not only unverified claims) there.

**Applied in full (2877c80).** Discover step 3: research workers append every version-dependent item they see to `ledger-candidates.jsonl`, marked verified or unverified.

## SI-006: No guidance on agent models or parallelism

**Skill:** corpus-discover (step 3, step 6)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The user had to specify "sonnet for agents, haiku if applicable, 10-15 in parallel". The session's own plan estimated
15-20 agents.

**Why it matters.** Without guidance a session either asks or picks expensive defaults. Different steps need different strength:
reading kernel source for cases needs a capable model; the source check and anchor mapping are narrower.

**Proposed change.** Add a short "Running agents" note to the skill: research per feature area on a mid-tier model, second-reader
checks and mechanical mapping on a small model, at most 10-15 in parallel, each agent given only its area's anchor lists. Leave the
user's instruction to override it.

**Applied (8f05568).** The conventions' section 0 gives model tiers per kind of work (mid for research and scripting, small for mechanical checks) and a limit of 10 to 15 workers at once, overridable by the user. Each skill's Workers table names the tier per unit.

## SI-007: "Phase 1" cannot be found from `main`

**Skill:** repository (README), corpus-pipeline
**Run:** first ext4 attempt, 4 December 2026

**Observed.** The first run started on `main`, where neither `DESIGN.md` nor the skills exist. The session searched the repo, sibling
folders and git history, found nothing defining "phase 1", and had to be told to look at other branches. It also found the index had
every file staged as deleted, and spent turns on repo hygiene and LFS settings.

**Why it matters.** Mostly a consequence of the work being on an unmerged branch, so it will fix itself on merge. Two small things
would still help.

**Proposed change.**
- Root `README.md`: one paragraph pointing to `DESIGN.md` and `.claude/skills/README.md`, so "phase N" resolves from the front page.
- `_shared/conventions.md`: say that phases 1 and 2 need no LFS content, so a pointer-only checkout is fine.

**Applied (2877c80).** Root README points to DESIGN.md and the skills, and says Phases 1 and 2 need no LFS content; conventions section 1 says the same.

## SI-008: Regex anchor extractor silently misses struct fields

**Skill:** corpus-discover (step 2)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The session wrote `tools/corpus/ext4/anchors/extract.py`, which parses C headers with regular expressions. Its first run
reported 343 struct fields and 3 structs "NOT FOUND" (the ACL entry structs are typedefs). Spot-checking by hand, the session found
superblock fields missing as well, which the script had not reported. It is now patching the parser. (On the good side, the script
already takes the source checkouts as arguments, which covers half of SI-001.)

**Why it matters.** The anchor lists are the completeness check for the whole catalog. A field the extractor drops never appears as
"unmapped", so the hole is invisible: exactly the failure the anchors exist to prevent. The skill says "extract by script" but not how
to know the script is complete.

**Proposed change.**
- Require a self-check for every anchor list: count the members of each struct a second, independent way and fail on a mismatch.
  Candidates: `pahole` or `bpftool btf dump` against a kernel built with BTF, `clang -Xclang -ast-dump=json` on the header, or the
  field tables in the format documentation.
- Prefer a real C front end (clang AST or pycparser on preprocessed headers) over regular expressions for struct fields; unions,
  several declarators on one line, arrays, typedefs and `#ifdef` blocks all trip regexes.
- Have the extractor exit non-zero on any "not found", so a partial list cannot be mistaken for a complete one.

**Applied (2877c80).** Discover step 2: extractors use a real C parser for structs, exit non-zero on anything not found, and self-check against an independent count (pahole, the documentation tables, or a plain count of `#define` lines).

**Validated (ext4 redo).** The rebuilt `tool-options` extractor caught a real error in the regex version: six tune2fs tokens
(`usr`, `grp`, `prj`, with and without `^`) were filed under `-E` instead of `-Q`. The rebuilt `ioctls` list matched the old one
(49 items), with both self-checks passing.
Later lists: `inode-flags` found `EXT4_INODE_COMPRBLK` (bit 9) that the regex missed; `enum-values` found 6 new items
(242 total); `struct-fields` grew from 343 to 380 fields across 49 structs, every struct's self-check passing. `special-inodes`,
`mount-options`, `feature-flags` and `xattr-namespaces` came out identical.

## SI-009: No orchestrator/worker split: the main session does worker jobs itself

**Skill:** all `corpus-*` skills, especially corpus-discover; `_shared/conventions.md`
**Run:** ext4 phase 1, 4 December 2026

**Observed.** About 250 transcript entries into the run, the session had launched no subagents. It fetched the sources, wrote and
debugged the anchor extractor, hand-checked struct fields against the headers, and wrote `sources.json`, all in its own context. Only
then did it write a brief and announce 15 research agents. The brief went into its temporary scratchpad, not the repository.

**Why it matters.** The user requires an orchestrator/worker pattern. The skills only mention parallel agents for feature research
(discover step 3) and the second-reader check (step 6), and say nothing about what the orchestrator itself should and should not do.
So the main session spends its context on grep output and parser debugging, and is already heavily loaded before the large merge and
mapping steps, where it most needs room. Briefs kept in a temp folder cannot be reused on a rerun or by another filesystem.

**Proposed change.**
- Add a "Roles" section to `_shared/conventions.md`, referenced from every skill:
  - **Orchestrator** (the main session): reads the skill, pins and records decisions, writes briefs, dispatches workers, merges
    their output files, runs the mechanical checks (unmapped report, constraint checks), and reports. It does not read driver
    source, parse dumps or debug scripts itself.
  - **Workers** (subagents): one bounded unit each, given a brief and only the inputs for that unit. They write their results to a
    file in the agreed format and return a short summary, not the content.
- Name the worker units per skill:
  - discover: fetch sources; one worker per anchor list (extract + self-check, see SI-008); one per feature area; one per area for
    the second-reader check; anchor-map gap filling per list.
  - version-survey: one worker per adjacent version pair.
  - prove-case: one worker per case (the skill is already shaped this way).
  - plan: one worker proposes the packing; the orchestrator runs the constraint check.
  - build / describe: one worker per image.
  - consume: one worker per image's diff for triage.
- Store briefs in the repository, `catalog/<fs>/briefs/<step>-<unit>.md`, and worker outputs in `catalog/<fs>/work/<step>/<unit>.jsonl`,
  so a rerun reuses them and the merge step is a script over files, not over agent replies.
- State the default models and parallelism with the roles (see SI-006).

**Applied.**
- 8f05568: conventions section 0, "Roles: orchestrator and workers": what the orchestrator does and must not do, what a worker gets and returns, briefs in `catalog/<fs>/briefs/`, outputs in `catalog/<fs>/work/<step>/`, model tiers, parallelism, mechanical verification.
- 59940d7: corpus-discover restructured; every step names its owner, with a Workers table, ID ranges allocated in briefs, and merges by script.
- a79b5ef: Workers sections in corpus-version-survey, corpus-prove-case, corpus-plan, corpus-build, corpus-describe and corpus-consume; corpus-pipeline tells the next session to start as orchestrator.

The running ext4 session was told by the user to switch to coordinating only, and did so before these commits; it is still working from its own temp brief.

## SI-010: No way to say a case needs one image per value of a volume-wide setting

**Skill:** `_shared/conventions.md` (case record), corpus-plan
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The names-area worker wrote `EXT4-NAMES-015` for the directory hash's signed/unsigned flag. That flag is set once per
filesystem, so covering the case takes two images, one with each value. The record has nowhere to say so; the orchestrator noted it
in its own reply ("I'll pass that to phase 2"), which lives only in that session's context.

**Why it matters.** `requires` describes one condition. A case whose point is that both values of a volume-wide setting must be read
correctly will be placed on one image and look covered. The note that it needs two exists only in a transcript.

**Proposed change.**
- Add `variants` to the case record: a list of volume-wide settings whose every listed value must appear in some image, e.g.
  `"variants": [{"setting": "s_flags.hash_signedness", "values": ["signed", "unsigned"]}]`.
- `corpus-plan`: treat each value as its own placement requirement; the constraint check fails if any value is missing from every
  image.
- General rule for the orchestrator: anything a worker reports that a later phase needs goes into a record or file, never only into
  the reply to the user.

**Applied (454d628), in Phase 1 rather than Phase 2.** The user pointed out that the session meant to hand this to Phase 2 as a
remark, and that it belongs in Phase 1. So the fix is in the catalog, and Phase 2 only reads it:
- conventions: a `variants` field in the case record, and the rule that everything a later phase needs is in the record, never only in
  a reply.
- corpus-discover: research workers fill `variants`; a new "Done means" section checks by script that every multi-valued volume-wide
  case has it, and that nothing is left as "pass to phase 2".
- corpus-plan: reads `variants` as required values and checks them, and sends a case back to Phase 1 rather than assuming.

## SI-011: Version claims written from recall with only a general citation

**Skill:** corpus-discover (step 3), `_shared/conventions.md` (sections 3 and 5)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The names-area worker stated that the old directory-entry format stored name lengths in 16 bits, citing only the general
directory documentation. The orchestrator flagged it as "the agent's recall" and left it for the second-reader check.

**Why it matters.** Version claims feed the decision to load an older driver, which is expensive. A wrong `since` or a wrong
description of an old format sends the version survey after something that does not exist, or hides something that does. The
second-reader check verifies what a citation says; it cannot verify a claim whose citation does not cover it.

**Proposed change.**
- Conventions section 5: a version claim (`since`, `written_by`, a description of an older form) needs a citation that names the
  version: the introducing commit, a release note, or a dated documentation section. Without one, leave the field empty and write the
  claim to `ledger-candidates.jsonl` as unverified.
- Research briefs: say that recall is allowed as a lead but never as a citation.
- Second-reader check: report a citation that does not support the specific claim as a failure, not as "unconfirmed".

**Applied (454d628), in Phase 1.** Version claims are settled before Phase 1 ends, not left for later:
- conventions section 5: "recall is a lead, never a citation"; `since` and `written_by` need a version-naming citation or stay empty,
  with the claim moved to `ledger-candidates.jsonl` as `unverified`.
- corpus-discover step 3 puts the rule in the research brief; step 6 treats a citation that does not support the claim as a
  disagreement, settled by a worker in Phase 1; "Done means" checks no version field is filled without such a citation.

## SI-012: Phase 1 output is full of maybes

**Skill:** corpus-discover (steps 3 and Done means), `_shared/conventions.md` (sections 3 and 5), corpus-pipeline
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The staged area files (`catalog/ext4/staging/*.cases.jsonl`) carry open questions as prose. A first lint run found 34
hedged fields outside quotations, plus "unknown" used as a value. Examples:
- EXT4-DIR-014: "May be impossible to leave in place … Possibly 'could-not-trigger'"
- EXT4-NAMES-018: "Probably becomes an htree dir"
- EXT4-BLOCKMAP-016: "Probably could-not-trigger with the real driver"
- EXT4-BLOCKMAP-021: "Expensive to prove; may end as could-not-trigger"
- EXT4-XATTR-027: "likely could-not-trigger without manual editing"
- EXT4-BLOCKMAP-001/002: "Since unknown"

**Why it matters.** Phase 1's output is the full scenario list, and it must be complete and definite. A "maybe" is a question handed to
Phase 2, which has no means to answer it: it reads `cases.jsonl` and packs images. Whether a case can be produced at all, and how, is
exactly what decides whether it needs an image of its own, an older driver, or goes on the not-covered list.

**Proposed change.**
- Conventions section 5: records state facts. No hedged wording outside quotations; a missing value is `null`, never "unknown"; a
  question a worker cannot answer becomes a follow-up unit, not a sentence in the record.
- Proving belongs to Phase 1: the phase ends with no case in `hypothesis`, so "may be impossible" is settled by trying it.
- New field `producible_by` (latest driver, latest tools with an option, older driver, format tools only, none), so how a case is made
  is recorded instead of guessed.
- A lint script that checks all of this, run in "Done means".

**Applied (e528606).**
- conventions: rule "The catalog states facts, not maybes"; `producible_by` in the record and the example; `hypothesis` exists only
  while Phase 1 runs.
- corpus-discover: intro says Phase 1 includes the version survey and proving; step 3 puts the rule and an example pair in the
  research brief; "Done means" runs the lint with `--final`.
- corpus-pipeline: steps 1-3 are Phase 1, and Phase 2 does not start until the lint passes.
- `tools/corpus/common/lint-catalog.py`: hedges (ignoring quoted text), "unknown" values, missing citations, version fields without a
  version-naming citation; with `--final`, cases still in `hypothesis` and proven cases without `producible_by`.

**Open.** The ext4 staging files predate this rule and need a pass: 226 cases are still `hypothesis`, and the hedged fields above need
a worker each. The lint flags a few legitimate uses (`0 means unknown` for `EXT4_FT_UNKNOWN`, "a reader may verify" for optional
checks); the research brief now says to write identifiers in backticks and to say "optional" for optional reader behaviour.

**Revised (2877c80), per the user:** proving stays out of Phase 1. Phase 1 (discover and version survey) ends with a document nobody has to doubt: every claim cited from a source actually read, none from memory, no source skipped. Cases leave it as `hypothesis` (cited, not yet produced). Phase 2 is now "Prove and plan": corpus-prove-case then corpus-plan. The lint runs plain at the end of Phase 1 and with `--proved` (renamed from `--final`) at the end of proving. Records make no forecast about producibility. New rule and check: every file under the pinned `paths` is read by some worker or listed in `sources-skipped.tsv` with a reason. DESIGN.md, the skills README and corpus-pipeline follow the new phase split.

**Note (2026-12-12, Fable's review):** Phase 1 ends at the wave limit (SI-096 revised); a wrong claim left is Phase 2's to find (SI-083); `incomplete` blocks Done only for records not yet written.

## SI-013: Parallel areas duplicate shared topics and guess each other's IDs

**Skill:** corpus-discover (step 3 briefs, and the merge)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** After all 15 area workers finished (782 staged cases), the merge had to remove duplicates and repair references by
hand. Several areas wrote the same case: revision 0, the directory-hash signedness flag, fast symlinks with an xattr block, inline
data combined with encryption. Their `interacts_with` fields held guessed IDs for cases in other areas, because a worker cannot see
what another worker numbers in parallel. The orchestrator gave the merge to one agent working by judgement, not to a script.

**Why it matters.** Deduplicating by judgement after the fact can drop a distinct case that only looks like a duplicate, and a guessed
cross-reference that happens to match a real ID points at the wrong case without any error.

**Proposed change.**
- Step 3 briefs: give each area an ownership list for the topics that sit between areas (who owns hash signedness, revision 0, inline
  plus encryption). A worker that meets a topic owned elsewhere records a reference, not a case.
- Cross-area references use a placeholder of the form `ref:<area>:<topic>`, never a guessed ID. The merge script resolves placeholders
  against the owning area's output and fails on any it cannot resolve.
- The merge is a script (it already says so): it reports duplicate titles and overlapping anchor mappings for a worker to settle, and
  does not delete anything itself.

**Applied (2877c80).** Discover step 3: `_common.md` lists cross-area topics with one owning area; cross-area references use `ref:<area>:<topic>` placeholders; the merge script resolves them, fails on unresolved ones, and reports likely duplicates for a worker without deleting anything.

**Seen again (ext4 redo).** The review of the 91 duplicates removed by judgement found 90 real and one wrong: EXT4-TIME-021
(`i_extra_isize` 0, which v7.3 treats as 32 and decodes timestamp bytes from) was a distinct state and had to be restored.
Another case (directory names with bytes 0x80 and up) had been folded into EXT4-SUPER-019 as extra trigger text and is being
split out again. Both are what the "report, never delete" merge rule is for.

## SI-014: Phase 1 researches one pinned version, but the format is a history

**Skill:** corpus-discover (steps 1-3), corpus-version-survey, DESIGN.md (Phase 1)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** Discover pinned a single kernel (v7.3) and read only that tree, leaving history to a later survey. The research workers
ran into version dependencies straight away anyway: the xattr entry hash used signed `char` for non-ASCII names before Linux 6.2 and
unsigned since; the directory-hash signedness flags came in with e2fsprogs 1.40; several defaults changed across e2fsprogs releases.
These ended up in a side file (`version-notes.jsonl`, 159 lines, many with no version or only "v7.3"), because the workers had only
one tree to cite.

**Why it matters.** A reader meets volumes written by every version in scope, so the subject of the catalog is the on-disk format
over its history, not one driver release. Researching one release and then surveying history afterwards does the reading twice,
and makes every version claim the hard case (recall, no citation) instead of the normal one.

**Applied (aaab39a), as agreed with the user.** Commit classification and full-history scans were considered and rejected:
too costly, and they rely on disciplined history that many filesystems lack. Instead:
- Work off "now". Discover pins the newest releases without asking (this also removes the "which version should we pin?"
  question the session asked at the start), and fetches with history.
- `since` is required on every case ("introduced in vX.Y"), found mechanically with `git log -S` on the defining symbol (follows
  content across renamed files) and `git describe --contains`; the lint checks it.
- Where today's code says "in the past we did X", both X and the current form become cases, linked by the new
  `supersedes` / `superseded_by` fields.
- corpus-version-survey is rewritten: the user sets a cut-off (effort to discover and to implement, against the likelihood of meeting
  volumes that old; typically 10 to 15 years); a script derives change points from `since`, past forms and ledger candidates; the
  checkpoint releases are those just before each change point, plus the cut-off; one worker per checkpoint reads that release for the
  identified changes (by symbol, not file name), writes the past-form cases and diffs that release's anchor lists against today's.
- DESIGN.md has a new subsection, "How history is found".

## SI-015: Orchestrator settles a person's decision itself when the question goes unanswered

**Skill:** corpus-pipeline ("Things only a person decides"), corpus-version-survey (step 1)
**Run:** ext4 phase 1, 4 December 2026

**Observed.** The session asked the user two questions (proving environment, version cut-off). With no answer, it wrapped up with
"I'm taking the defaults: a QEMU v7.3 VM for proving and Linux 2.6.28 as the survey cut-off". The cut-off is listed in the skills
as a decision only a person makes.

**Why it matters.** The cut-off sets the size of the version work and of every reader that implements the old forms. A default
taken silently by an agent looks the same in the files as a decision the user made.

**Applied (99e04d8).** corpus-pipeline: do not settle a person's decision yourself, not even with your own recommended option;
carry on with independent work and ask again. corpus-version-survey step 1: same, and record who gave the cut-off. (The proving
environment is no longer a question at all, after SI-004.)

**Note (2026-12-12, Fable's review):** a pre-flight answer the user delegates is marked "(orchestrator, delegated by the user)" and is a user ruling; an orchestrator's inference (as SI-080's codec placement) goes to the user as a question at the next pre-flight or report.

## SI-016: Tool prerequisites unlisted; orchestrator installs them itself

**Skill:** `_shared/environments.md`, corpus-discover (step 2), conventions section 0
**Run:** ext4 phase 1, 4 December 2026

**Observed.** After the anchor-extractor rule changed to "use a real C parser" (SI-008), the orchestrator checked WSL itself: no
`clang`, and `sudo` needs a password. It then tried to install `libclang` and `pycparser` into a venv under the source cache; the
first attempt failed (PEP 668 / a venv on `/mnt/c`), and it retried with a venv in the WSL home directory. All of this ran in the
orchestrator, not a worker.

**Why it matters.** Setup trial-and-error is worker work (SI-009) and fills the orchestrator's context. The skills name tools
(`clang`, `pahole`, LKL, e2fsprogs from source) without saying what must be present or how to get them without root.

**Proposed change.**
- `environments.md`: a "Prerequisites" table per route (Python packages, compilers, `pahole`, build dependencies for e2fsprogs and
  LKL), with a no-root way for each: a venv in the Linux home directory (not on `/mnt/c`), `pip install libclang pycparser`, building
  into `$HOME/.local`.
- Make environment setup a worker unit in discover too (step 2 needs the parser), writing `tools/corpus/<fs>/env/` scripts, and have
  the orchestrator only check its report. Ask the user only for what needs root.

**Decision (user, 5 December 2026, recorded with SI-033, which "takes in SI-016"):** the prerequisites list and the setup worker unit were adopted as proposed; applied in 9cd257d.

## SI-017: "Pin broadly" plus "read every file" makes coverage expensive

**Skill:** corpus-discover (step 1 paths; Done means), conventions section 5 (every pinned source is read)
**Run:** ext4 phase 1 redo, 4 December 2026

**Observed.** The coverage script found 2,004 files in scope (about 357k lines). 155 are cited by a case and 846 (about 211k lines)
are uncited, which the session split into 30 reading groups for 30 workers. The paths list is broad because SI-002 said "too many is
cheap", which stopped being true once SI-012 required every file under the paths to be read. The script also hit citation forms it
could not match: a directory (`fs/jbd2`), a test directory not split into files, a file outside the pinned paths (e2fsprogs
`lib/support/quotaio*.c`), and a cited test missing from the cache.

**Why it matters.** Most of those files cannot change the catalog (build glue, translations, test harnesses, in-memory-only code),
but each costs a reading worker. Narrowing the paths would bring back the risk SI-002 was about.

**Proposed change.**
- Keep the paths broad, but triage before reading: a small-tier worker per directory sorts files by whether they touch the on-disk
  format (they use an on-disk struct, flag or constant from the anchor lists, or read or write a block), with a mechanical pre-pass
  that greps for anchor symbols. Files with no anchor symbol and no I/O go to `sources-skipped.tsv` in bulk with the reason;
  only the rest get a full reading.
- Allow a skip by directory (`e2fsprogs/po/`, `tests/*/expect*`) with one reason.
- Citations name files, not directories; the merge script rejects a directory citation, and a cited file outside `paths` is
  added to `paths`.

**Applied (95cd98f).** corpus-discover has a new step 6a, "Source coverage": list by script (reporting directory citations and
cited files outside `paths`), pre-sort uncited files by anchor-symbol and block-I/O hits, a small-tier triage worker per directory
for files with no hits (bulk or whole-directory set-aside with a reason; unsure means read), then mid-tier reading groups of about
10,000 lines. Conventions section 5: the rule is now "accounted for", set-aside decided by triage, and citations must name files.
Step 1 keeps broad paths (adds e2fsprogs `lib/support/`). Step 2 also asks each extractor worker to show the non-zero exit by
running against a wrong source root, as the ext4 feature-flags worker did unprompted.

## SI-018: `requires`/`excludes` written as free text, so Phase 2 cannot pack by script

**Skill:** `_shared/conventions.md` (section 3), lint
**Run:** ext4 phase 1 redo, 4 December 2026

**Observed.** The 693 cases hold 325 distinct `requires`/`excludes` values as free text ("mkfs -O bigalloc,extents -b 4096").
The session found it while checking cross-references and planned a worker to normalise them. The cause is in the skill: the
record example itself had free text (`"inode too small to hold the xattr in-inode"`) and the field was described only as "format
options or other cases".

**Why it matters.** corpus-plan packs images and checks constraints by script. Free text forces a judgement step there, which is
where an exclusion gets misread.

**Applied (9cd6256).** The field is now structured: `{"option": "<tool>:<option>", "value": ...}` keyed to the tool-options
anchor list, `{"mount": ...}`, or `{"case": ...}`; non-option conditions belong in `trigger`. The example is fixed. The lint
reports any entry that is not in one of those forms.

## SI-019: Phase 1 leaves ~150 files: work files and briefs mixed with the output

**Skill:** `_shared/conventions.md` (section 1 layout, section 0 briefs and work), every skill's Workers section
**Run:** ext4 phase 1 redo, 4 December 2026. Raised by the user; to be followed up, not changed mid-run.

**Observed.** 148 untracked files under `catalog/ext4/` and `tools/corpus/ext4/`: 6 top-level catalog files, 11 anchor lists,
9 briefs, about 100 worker outputs under `work/` (research 45, anchors 21, check 16, coverage 6, since 5, xref 4, ...), and 23
scripts, some of them in the catalog. The user expected Phase 1's output to be a small set of text documents. The skills caused
this: conventions section 0 and the layout put `briefs/` and `work/<step>/` inside `catalog/<fs>/`.

**Why it matters.** The catalog is what later phases and people read; intermediate worker files make it hard to see, and committing
them adds noise for no reuse. Briefs are either generic (and belong in the skills as templates) or one-off (and belong in scratch).

**Proposed change (to decide after the run).**
- Define Phase 1's output exactly: `sources.json`, `anchors/*.tsv`, `anchor-map.tsv`, `cases.jsonl`, `ledger-candidates.jsonl`,
  `checkpoints.json`, `sources-skipped.tsv`, plus perhaps one readable summary. Nothing else in `catalog/<fs>/`.
- Scripts only in `tools/corpus/<fs>/` (or `common/`), never in `catalog/`; keep only the ones a rerun needs (fetch, anchors,
  merge, lint, since, coverage) and drop one-off helpers.
- Worker briefs and outputs go to an untracked work folder (for example `.corpus-work/<fs>/`, git-ignored). Generic brief text
  that every run repeats moves into the skills as templates.
- A "Done means" check that `catalog/<fs>/` holds only the listed files.

**Seen again (end of ext4 Phase 1, 5 December 2026).** The final report `catalog/ext4/phase1-report.md` is 157 KB and about 1,200
lines, with 32 questions in section 8 and four appendices. It is a complete record, but not a document a person reads in one sitting.
The questions a person must answer are buried in it. Proposed addition: Phase 1 ends with a short summary (counts, drivers needed)
and a separate `questions.md` with one line per decision, each linking to the detail; the long report stays as reference.

**Decision (user, 5 December 2026).** The committed output must hold the test cases and their details, enough for two uses:
building images and writing parser tests from them, and finding out later whether a given feature of the official driver is
covered by a case. It is the structured files plus a reduced report. Everything else is working material.
- **Committed in `catalog/<fs>/`, structured:** `sources.json`, `anchors/*.tsv`, `anchor-map.tsv` (driver feature to case: the
  coverage lookup), `cases.jsonl`, `invariants.jsonl`, `ledger.jsonl`, `checkpoints.json`, `sources-skipped.tsv`.
- **Committed in `catalog/<fs>/`, one reduced report (`report.md`):** only what the structured files do not hold:
  - a short summary (counts, drivers and tool builds needed);
  - the rules and decisions applied during the run, with their reasons (the ext4 report's section 7: scope rules, doc and code
    conflicts and which side was followed, folded or split records);
  - notes for Phase 2 (the ext4 report's section 9: build hosts and configure flags, images to keep before a migrating mount,
    page-size and kernel-config dependencies).
  No lists that repeat the structured files; a script can render those when wanted.
- **Not committed:** questions for the user. They are answered before the commit, and the answers land in the records or in the
  report's decisions section. Also not committed: worker briefs, worker outputs and logs, kept in a git-ignored `.corpus-work/<fs>/`
  in the repository. Brief text that every run repeats becomes a template in the skills.
- **Committed in `tools/corpus/<fs>/` and `tools/corpus/common/`:** the scripts a rerun needs (fetch, extractors, merge, checks).
  One-off helpers are not kept.
- "Done means" gains a check that `catalog/<fs>/` holds only the listed files.
- Correction: the ext4 report was written by a worker, not generated by a script; nothing regenerates it today.

**Note (2026-12-12, Fable's review):** a catalog README never sends the reader to `.corpus-work/`; what a resumer needs (open-question groups, decisions) goes in the README or `rules.md` (the catalog fix passes move it).

## SI-020: No rule for test suites: nearly all e2fsprogs test directories go to full reading

**Skill:** corpus-discover (step 6a triage), conventions section 5
**Run:** ext4 phase 1 redo, 5 December 2026

**Observed.** The triage of the e2fsprogs test suite (one of three parts, 122 test directories) kept 116 for reading and set aside 6.
Most e2fsprogs tests are a small, often deliberately corrupted image plus the expected e2fsck output. The triage brief had no rule
for them, so "unsure means read" kept nearly all.

**Why it matters.** The corpus is origin-built: it covers forms the driver writes, not hand-damaged images. A corruption test
tells us what e2fsck repairs, which is mostly outside Phase 1. But some tests are the only record of a rare state or an old form
(images made by old kernels, interrupted resize, odd feature combinations), so setting them all aside would lose leads.

**Proposed change.** Decide per filesystem how test suites count, and state it in the triage brief. A default: a test directory is
read only for its name and description (`name` file, script header), not its image or expected output. A test that describes a form
the driver writes, a state, or an old-version image is a lead and gets a case, or a past-form case citing the test. Corruption-only
tests are set aside together as "repair scenario, not an origin-built form". This needs the user's view on whether repair
scenarios are in scope at all.

**Resolved (5ce91e4) by SI-021.** The checker's test suite is set aside in discover's coverage triage as a whole, with the reason
"read by corpus-invariants". Its damaged images are failure cases; a test that describes a driver-written form is passed back as a
feature-case lead.

## SI-021: No place for failure cases (corrupt volumes, strict vs lenient)

**Skill:** new `corpus-invariants`; conventions (layout), corpus-discover (6a), corpus-pipeline, README, DESIGN.md
**Run:** raised by the user while discussing SI-020, 5 December 2026

**Observed.** The pipeline covers only what the driver writes. The user's SQLite reader has a strict mode (every validation failure
stops) and a lenient mode (lenient checks pass, strict ones such as loop guards still fail), and the corpus had nowhere to record
which rules exist and how a reader should treat each. Counting failures by bit flips is unbounded.

**Applied (5ce91e4), as agreed: Phase 1, separate artifact.**
- New skill `corpus-invariants`: one case per rule, not per bit, in `catalog/<fs>/invariants.jsonl` (IDs `<FS>-INV-<AREA>-<NNN>`),
  each with a `break` (one targeted edit on a corpus image), the enforcing check, and `expected` for strict and lenient. The class
  comes from the reference: refused by the driver means strict; tolerated, or fixed by the checker without loss, means lenient;
  loops and unbounded structures are always strict.
- Completeness is checked against lists extracted by script: e2fsck's problem table, the driver's corruption-report sites and
  validation functions, checksummed structures, and the checker's test suite as examples.
- Random bit flips stay with fuzzing in Phase 5.
- DESIGN.md has a subsection "Failure cases: a second Phase 1 artifact"; the pipeline runs it alongside the version survey.
- Not yet done: how Phase 2 builds the failure images and how Phase 5 consumes them (both follow from `break` and `expected`).

## SI-022: Whole-tree libclang scan never finishes; worker fills in guessed names

**Skill:** corpus-discover (step 2), corpus-invariants (step 1), conventions section 5
**Run:** ext4 phase 1, invariants list "checksums", 5 December 2026

**Observed.** The checksums list worker wrote a libclang-based script, but its first scan was still running after many minutes and
never completed. The worker stopped, and had put some function names in from guesswork instead of from the scan.

**Why it matters.** The SI-008 rule ("use a real C parser") did not say how to keep it affordable, and parsing every kernel file with
full includes is slow. Worse, a worker that runs out of road filled the gap from memory, which is exactly what the anchor lists exist
to prevent; nothing flagged the guessed rows as guessed.

**Proposed change.**
- Step 2 (and invariants step 1): narrow first, parse second. A plain text pre-filter (grep for the symbol pattern, e.g.
  `_csum`, `crc32c`) picks the few files to parse; only those go through the C parser, one file at a time, with a per-file time
  limit and a total limit in the brief. Parse headers on their own where the structs live.
- Conventions section 5: a worker that cannot finish reports "incomplete" with what is missing, and writes no rows it did not
  extract. A guessed row is worse than a missing one, because the completeness check cannot see it.
- Each extractor records, per row, how it was found (`parsed`, `pre-filter only`), so a self-check can count the two.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-023: Every `since` counted as a change point, so checkpoints approach one release each

**Skill:** corpus-version-survey (steps 2 and 3)
**Run:** ext4 version survey, first provisional run, 5 December 2026

**Observed.** The change-points script found 66 change points and picked 48 releases to read, before most cases even had their
`since` values (677 more are about to be applied). Following the skill as written, the count would grow towards one checkpoint per
release in 2.6.28 to v7.3.

**Why it matters.** The skill's step 2 listed "every case's `since`" as a change point. A plain "introduced in vX" has no older form
to read: older releases simply did not write the feature, which the version range already records. Counting those makes the survey
read almost every release, which is the cost SI-014 set out to avoid. Step 3's "merge neighbouring ones" gave no rule.

**Applied (11337a0).** Step 2: a change point is a change in the form, meaning or default of something already in scope (past-form
cases, ledger candidates describing a changed form, a new value in an existing field); a plain `since` is not one. Each change point
carries the range of releases that wrote the older form. Step 3: choose the smallest set of releases with one inside every range
(greedy by range end, preferring long-term releases), plus the cut-off; a list approaching one release per change point is a
warning sign.

**Validated (ext4).** Rerun under the new rule on the current catalog: 34 change points and 4 checkpoint releases to read (plus the
cut-off), against 66 change points and 48 releases before. Excluding plain `since` values removed 139 cases from the change points.

## SI-024: Class rule does not cover checks that only fire on write paths

**Skill:** corpus-invariants ("Strict and lenient")
**Run:** ext4 invariants, GROUPS area, 5 December 2026

**Observed.** The GROUPS worker left a dozen rules with no settled class (GROUPS-013, -014, -020, -022, -024, -025, -033 to -037). For
some, the kernel reports the error only on the allocate, free or lazy-init paths, never while reading. For others, only e2fsck
notices. The skill's table classes by "the driver refuses it" against "tolerates it", which has no answer for a check the driver
makes only when it writes.

**Why it matters.** A reader that only reads never reaches those paths, so treating such a rule as strict makes it reject volumes
the reference driver mounts and reads happily. A reader that also writes (DiscUtils does) must not allocate from a corrupt bitmap.

**Proposed change.** Class per access mode: `expected` gets `read` and `write` sides, each with strict and lenient. A check the
kernel makes only on write paths is lenient for reading (tolerate and report) and strict for writing (refuse to write, or refuse
read-write mount). A rule only e2fsck notices follows the existing rule (fix without loss: lenient; fix discards data: strict),
applied to reading. Update the record example and the table.

**Seen again (end of ext4 Phase 1, 5 December 2026).** With no rule in the skill, the orchestrator settled the classes by 16
"readings" of its own (report section 6) and flagged them for confirmation. The main ones the skill should decide:
- **Write-path-only check:** class follows e2fsck (the read side of the proposal above).
- **Refuse read-write mount only** (read-only mount goes on): counted as tolerated, so lenient (SUPER-022 changed class on this).
- **`ext4_error()` without an error return:** counted as warn-continue, because mke2fs defaults to `errors=continue`. The class
  would flip under `errors=remount-ro`. The skill should name the mount settings the class is judged under.
- **What counts as data loss:** e2fsck dropping orphan entries is counted as no loss (lenient); dropping quota limits as loss (strict).
The `read`/`write` split above would settle the first two. The other two need a sentence each in the skill. These are report
questions 17 to 21, 31 and 32.

**Decision (user, 5 December 2026).** Strict and lenient are a reader's policy, and they mean different things for a recovery reader
(read as much as possible; the user's SQLite reader) and for a driver that aims to behave like the official one (DiscUtils). The
corpus does not choose. The proposed read/write split is dropped too.

Each invariant records, as cited facts, what the official programs do (SI-026):
- **Kernel action:** refuses the mount; mounts read-only only; mounts, then fails on access to the object (`EIO`, `EFSCORRUPTED`);
  remounts read-only on meeting it; logs and carries on; does not notice. Read and write paths separately where they differ (a
  check made only on allocate, free or lazy init).
- **Mount settings it depends on**, such as `errors=continue` against `errors=remount-ro`.
- **Checker action:** fixes it without loss; fixes it and discards data; reports only; aborts.

The `expected` strict/lenient field and the class table in corpus-invariants go. A consumer derives its own policy from these facts
later (for DiscUtils, a driver mode that follows the kernel column). The session's 16 "class readings" and report questions 17 to
21, 31 and 32 become moot; the facts behind them are kept.

**Revised 2026-12-12 (user, after Fable's review):** reader words become a small general set with tests, the entry point in `path`
(record-format version 2, section 7): `refuses` replaces `refuse-mount` and `refuses-attach`; `read-only-only` replaces
`mount-ro-only` and `attaches-read-only`; `goes-read-only` replaces `remount-ro`; `error-on-access` absorbs `read-range-fails`.
Paths are `mount`, `attach`, `open`, `read`, `write`. One scripted migration: `tools/corpus/common/migrate-reader-words.py`.

## SI-025: A worker cleared the shared output folder other workers write to

**Skill:** _shared/conventions.md (section 0, orchestrator and workers)
**Run:** ext4 round-2 source checks, 5 December 2026

**Observed.** Six source-check workers ran in parallel, each writing its area files into one shared `work/` folder. One worker
cleared that folder while the others were still writing. The orchestrator found that nothing was lost (each area file still had
one line per citation in its packet), but only by recounting.

**Why it matters.** A worker that tidies "its" output folder before writing can silently delete another worker's finished output.
The merge would then see an area as empty or short, and only a count check would catch it.

**Proposed change.** Conventions section 0: each worker writes only to its own subfolder or files named in its brief
(`work/<step>/<unit>/`), never deletes anything it did not create in this run, and the merge script checks per unit that the
expected count of output lines is present before merging.

**Related (same run).** A worker's second report never arrived and had to be asked for again, and the last merge was cut off by a
usage limit and resumed. The session handled both, by checking what was already applied. The merge scripts should be resumable by
design (apply each operation once, by ID, and log what was applied), and the brief should say a worker reports once, at the end,
with everything.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-026: No definition of a "writer", so `since` means different things in different cases

**Skill:** conventions (case record: `since`, `written_by`), corpus-discover (step 3)
**Run:** ext4 Phase 1, whole run; report sections 7 and 8, 5 December 2026

**Observed.** Conventions define `since` as the "driver or format version that introduced it". For ext4 that has two readings: the
kernel release that first defines the feature, or the first tool release that writes the form (often e2fsprogs, years later). The
session made its own "writer rule" partway through (the earliest release, kernel or tool, that writes the form automatically;
`debugfs` field pokes are not writers; fuse2fs is; the ext3 driver is, up to v4.3; an environment variable of a tool counts as an
option). It applied the rule to 8 cases and left 19 others on the other reading. Eleven of the 32 report questions come from this
gap: 1 to 6, 8, 15, 26, 28, and 3 (is an OS driver outside the pinned trees, such as the Hurd's, a writer?) and 2 (is Lustre?).

**Why it matters.** `since` drives which driver Phase 2 builds an image with. Two readings in one catalog mean some cases are built
with a tool that cannot write them, and the change points and checkpoints shift with the reading.

**Proposed change.** Conventions, a short "Writers" paragraph that defines:
- A writer is a pinned program that produces the form in normal use: the driver, or a format or repair tool. A manual field edit
  (`debugfs set_*`) is not a writer; it is how Phase 2 makes invariant breaks.
- `since` is the first release of any writer that produces the form; the release that only defines or reads it goes in `notes`.
- Whether out-of-tree writers (other OS drivers, forks such as Lustre) count is a per-filesystem decision for the user, recorded
  in `sources.json`.
- `written_by.from` equals `since` unless the case says why not.

**Decision (user, 5 December 2026).**
- `since` is the first release of any writer that produces the form. The release that first defines or reads it goes in `notes`.
- Writers are the official ones only: the filesystem's own driver, and the official user-space tools for that filesystem. For ext4
  that is the kernel driver (with the in-tree ext3 driver up to its removal), and e2fsprogs (mke2fs, tune2fs, resize2fs, e2fsck,
  fuse2fs and the rest). Out-of-tree and other-OS writers (the Hurd, Lustre, BSD or Windows drivers, and DiscUtils itself) are not
  writers. There are many such tools; the goal is images the official driver reads and understands.
- A manual field edit (`debugfs set_*`) is not a writer.
- The "per-filesystem decision on out-of-tree writers" in the proposal is dropped: the rule is the same for every filesystem. The
  official set is named per filesystem in `sources.json`.
- Where an out-of-tree form still goes (retired, invariant, or a case the official driver reads) is SI-027.

**Revised 2026-12-12 (user, after Fable's review):** retired in favour of SI-060 item 1 and SI-071: peer writers are in scope as
`common-writer`. ext4's pre-flight writers question is asked again (which peer writers does a reader meet, for example Android's
make_ext4fs, FreeBSD's ext2fs). Action to run.

## SI-027: No rule for where a form goes: feature case, invariant, or retired

**Skill:** conventions (status values), corpus-discover (step 3), corpus-invariants
**Run:** ext4 Phase 1, writer step and merge runs 7 and 8, 5 December 2026

**Observed.** The session retired 85 cases under reasons it made up: "out of scope (cut-off)" 7, "defined, never written" 16, "no
automatic writer (moved to invariants)" 26, "failure case (moved to invariants)" 34, "no path in the pinned drivers" 2. A form no
writer produces became an invariant (a rule a reader checks), even where the reference driver reads it without complaint. Report
questions 13, 20, 23, 29 and 30 ask the user to review these moves one by one.

**Why it matters.** The line between "a valid volume a reader must handle" and "a broken volume a reader must detect" decides what
gets built in Phase 2 and what a parser is held to. Retirement hides a form from Phase 2 entirely. Each move is a judgement, and
without a rule they are made inconsistently and reviewed one at a time.

**Proposed change.** Conventions, a table of the outcomes, each with its test:
- **Case:** a writer produces it (SI-026).
- **Invariant:** no writer produces it, and the reference driver or checker refuses or repairs it.
- **Case with no writer** (a new status such as `reader-only`): no writer produces it, but the reference driver reads it as valid.
  Phase 2 builds it by a field edit, like an invariant break.
- **Retired:** only for wrong, duplicate or out-of-scope records; the reason is one of a fixed list.
Each retired or moved case keeps a pointer to where it went (`moved_to`), and lint checks it.

**Decision (user, 5 December 2026).** Option 1: do what the official driver does.
- A form no official writer (SI-026) produces is an invariant if the official driver or checker refuses or repairs it, and a case
  with status `reader-only` if the official driver reads it as valid. Phase 2 builds `reader-only` cases by a manual field edit,
  and a reader must accept them.
- Retire only wrong, duplicate or out-of-scope records.
- The alternative considered was to drop these forms (read them, ignore the fields nobody else reads, never call it corruption).
  The user leans to option 1 but noted that dropping stays a fallback if `reader-only` turns out to cost more than it is worth;
  revisit after the first Phase 2 run on ext4 by counting `reader-only` cases and what proving them took.
- The session's existing moves (16 "defined, never written", 26 "no automatic writer", TIME-021 to INV INODE-053) are re-sorted
  by this rule when the session is re-prompted.

## SI-028: `written_by` holds one range and is mostly left empty

**Skill:** conventions (case record)
**Run:** ext4 Phase 1, report section 9 items 16 and 17, question 12

**Observed.** 493 of 760 live cases have `written_by.from` null. RESIZE-006 has two separate write ranges (an explicit request before
e2fsprogs 1.40.9, and automatic from 1.43 to 1.44.2) and the field holds one.

**Why it matters.** Phase 2 picks a builder from `written_by`; a null means it falls back to `since` and guesses. A form written in two
separate periods by different paths cannot be expressed.

**Proposed change.** `written_by` becomes a list of ranges, each `{from, to, writer, option}`, and is required for every live case
(lint). One range is the common case.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-029: Ledger rows are per change point and tag, not per change

**Skill:** corpus-version-survey (steps 2 and 5)
**Run:** ext4 Phase 1, report section 9 item 18, 5 December 2026

**Observed.** The ledger has 105 rows, but 13 groups of rows describe the same change at different release tags (V-010/V-011,
V-026/V-087/V-090, V-044/V-045/V-046 and others). V-028 does the opposite: it lumps a RAID stripe-width change and XATTR-011's fuse2fs
name filter into one row.

**Why it matters.** The ledger count does not say how many changes there are, and a row with two changes gets one driver decision for
both.

**Proposed change.** Step 2: one change point per change, identified by what changed (field or flag plus the kind of change), with the
releases where it happened as a list. Step 5: one ledger row per change point. A check script flags rows that name cases from
unrelated areas.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-030: Citations need files outside the pinned paths, and nothing says how to add them

**Skill:** corpus-discover (step 1 paths list), conventions section 5
**Run:** ext4 Phase 1, report section 7 "Sources", questions 14 and 25

**Observed.** The session added `fs/readdir.c` to the kernel paths partway through. OWNER-005 and OWNER-011 rest on `kernel/user.c` and
`fs/inode.c`, and INV INODE-051 on `kernel/user_namespace.c`, none of them pinned or fetched, so those claims are stated without a
citation into the file, or left unresolved.

**Why it matters.** Section 5 says every claim is cited, and the coverage check says every pinned file is read. A file needed but not
pinned falls between the two: not read, and not cited.

**Proposed change.** Step 1: add the VFS and generic kernel files the driver calls for names, ownership and directories to the ext4
paths list. Section 5: when a worker needs a file outside the paths, it reports the file. The orchestrator adds it to `sources.json`
and the coverage list, and has it read, before merging the claim.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-031: Extractors written against "now" fail at older tags

**Skill:** corpus-discover (step 2), corpus-version-survey (step 4)
**Run:** ext4 version survey, report section 9 item 20

**Observed.** The version survey runs the anchor extractors at each checkpoint tag and diffs the lists. The extractors needed
`--at-tag` fixes, and still fail for `struct-fields` and `xattr-namespaces` at older tags. Mount options at releases before the
kernel's `fs_parser` (a `tokens[]` table instead) are not extracted and show as ABSENT, which reads as "option did not exist".

**Why it matters.** The anchor diff is how the survey finds forms nobody flagged. A false ABSENT hides a real difference, or creates
a false one.

**Proposed change.** Step 2: extractors must fail (non-zero exit), not report ABSENT, when the structure they parse is not there at a
tag. Survey step 4: before the diff, run each extractor's self-check at the oldest checkpoint and fix or report the extractor first.

**Decision (user, 5 December 2026).** Accepted as proposed.

## SI-032: Stable back-ports and point releases between checkpoints are out of view

**Skill:** corpus-version-survey (steps 1 and 3)
**Run:** ext4 Phase 1, report section 9 item 21

**Observed.** The survey reads mainline release tags only. Fixes back-ported to stable kernels (5.10.y, 5.15.y and so on), and e2fsprogs
point releases between checkpoints, were not traced. A distribution kernel can write a form at a different version from mainline.

**Why it matters.** `since` and `written_by` are stated as mainline versions. A volume from a distribution kernel can carry a form
"before" its `since`. Whether that matters is a scope decision, like the cut-off.

**Proposed change (needs your decision).** Either state in the skill that versions are mainline and stable branches are out of scope,
or add a step: for each change point whose fix commit is tagged for stable (`Cc: stable`), record the stable releases it reached.

**Decision (user, 5 December 2026).** Mainline only. Back-ports are not traced: stable branches should not carry format features,
and the corpus tests forms, not which kernel build wrote them. The skill states that every version in the catalog is a mainline
release (for tools, an upstream release tag), and that stable and distribution branches are out of scope. Point releases of tools
between checkpoints stay as they are: read only where a change point's range needs them.

## SI-033: The session changed shared tools in `tools/corpus/common/`; nothing says how that gets reviewed

**Skill:** conventions (layout), all skills
**Run:** ext4 Phase 1, end of run, 5 December 2026

**Observed.** Uncommitted at the end of the run: `tools/corpus/common/lint-catalog.py` changed (cases marked not-relevant now also
need `since`, which matches the conventions text "required on every case"), and a new `tools/corpus/common/change_points.py` (version
survey steps 2 and 3, filesystem-independent, 450 lines with its rules in the header). Both are skill tooling, used by every
filesystem.

**Why it matters.** Shared tools change what every later run accepts. A change made inside one filesystem's run is reviewed only if
someone looks.

**Proposed change.** Conventions: `tools/corpus/common/` belongs to the skills. A run may change it, but lists each change in its
report under "Shared tool changes", and they are committed with the skills, separately from the catalog. For now: review the two
files and commit them with the skills.

**Decision (user, 5 December 2026).** ext4 is the first catalog, so nothing is shared with a second filesystem yet; who owns
`common/` is settled when a second filesystem reuses something. What is decided now is which scripts are kept, and that they must
be reusable over time, by a later run on a different machine.
- **Kept and committed:** fetch (`tools/corpus/<fs>/fetch-sources.sh`), the extractors (`anchors/`, `invariants/`; rerun on a new
  driver release and diffed against `anchor-map.tsv`, they show which features have no case yet), and the checks (`lint-catalog.py`,
  `check_ledger.py`, `check_refs.py`, `coverage.py`, `compare_check.py`; filesystem-independent ones in `common/`).
- **Not kept:** merge, apply, normalise, assemble, packet and lookup plumbing. It is tied to one run's worker output format; it goes
  to `.corpus-work/<fs>/`. `change_points.py` is the exception if it proves filesystem-independent on review (version survey
  steps 2 and 3).
- **Portable:**
  - no machine paths; the ext4 run left one, `/mnt/c/Users/<user>/.cache/corpus-src` in the usage text of
    `invariants/kernel-checks.py`;
  - paths come from `CORPUS_SRC` and the repository root;
  - each script's header says how to run it and what it needs. The ext4 extractors need WSL or Linux, Python with the
    `clang` bindings, libclang and gcc;
  - one `tools/corpus/requirements.txt`, and a short `tools/corpus/README.md` with setup on a fresh machine;
  - `__pycache__` is git-ignored.
  This takes in SI-016 (tool prerequisites unlisted).
- **Done means** for Phase 1 gains: the kept scripts run from a clean clone with only the documented setup (checked by running the
  checks and one extractor from a fresh shell with nothing but `CORPUS_SRC` set).

**Note (2026-12-12, Fable's review):** "merge, apply and packet plumbing is not kept" is superseded by SI-066, SI-068 and SI-100 (`driver.py`, `merge.py`, `packets.py`, `wave.py` are committed common tools).

## SI-034: Gaps pass silently: guesses, empty fields and "not found" look like results

**Skill:** conventions section 5, every skill's "Done means", `lint-catalog.py`, all scripts
**Run:** ext4 Phase 1, whole run; raised by the user, 5 December 2026

**Observed.** The hedge lint keeps "may", "likely" and "unclear" out of the record text, and the ext4 records are clean of them. The
gaps moved elsewhere, where nothing checks them:
- **Empty fields:** 493 of 760 live cases have `written_by.from` null. A null reads the same whether nobody looked, or someone looked
  and found nothing.
- **Guesses:** a worker whose libclang scan never finished filled in function names from memory (SI-022).
- **False negatives:** extractors run at older tags report ABSENT when they failed to parse (SI-031); "absent" then reads as a fact
  about the old driver.
- **Unrecorded searches:** "no release wrote an older form" and "no driver sets this flag" are negative claims. Some carry the grep
  that backs them (ledger V-049, V-055); others do not.
- **Soft verdicts:** the writer audit left 16 cases "unclear", and 19 `since` values were judged "convention-only" and left alone.
- **Unresolved and untraced:** INV INODE-051 is "unresolved" because a file was not fetched (SI-030), and back-ports were "not
  traced" (now out of scope, SI-032).

**Why it matters.** The corpus is too large for any contributor to check by hand: 847 cases, 396 invariants, 105 ledger rows, each
with citations into two source trees and a dozen releases. A guess or a silent gap is only found when a test fails years later, and
then nobody can tell which other records were made the same way. A run must therefore either prove a claim or stop and say what it
could not do. The hedge lint only covers wording; it does not cover data that is missing or was guessed.

**Decision (user, 5 December 2026).** Skills fail loudly. Applied as a principle in conventions section 5, and enforced mechanically:
- **Every claim has one of three outcomes**, and the record says which:
  - **found**, with a citation;
  - **checked and absent**, with the search that shows it (command or symbol, tree, tag), so anyone can rerun it;
  - **incomplete**, with what is missing and why.
  There is no fourth state. An empty field, "unknown", "unclear", "not found" without a search, and "not traced" are lint errors.
- **Incomplete blocks Done.** A Phase ends with zero incomplete records, or each one becomes a question for the user. It is never
  quietly carried into the next phase.
- **Workers stop rather than guess.** A worker that runs out of time, tools or sources reports "incomplete" with what is missing, and
  writes no row it did not derive (SI-022). The orchestrator treats a guess found later as a failed worker, and redoes the unit.
- **Scripts fail with a non-zero exit** on anything they cannot do: a missing source file, a structure they cannot parse, a count
  that disagrees with the self-check. They never print a default value or ABSENT in place of an error (SI-031).
- **Negative claims are reproducible.** "Absent", "never written" and "no driver does X" carry the search in the record (a `searched`
  entry beside `source`), and the checks rerun a sample of them.
- **Lint grows with it:** required fields may not be null (SI-028 makes `written_by` required); `incomplete` is a status the
  `--proved` and Phase 1 Done checks count; a negative claim without `searched` is an error.
- **Done means** in every skill states the counts: records found, checked-absent, incomplete (must be 0 or raised as questions).

**Note (2026-12-12, Fable's review):** Phase 1 ends at the wave limit (SI-096 revised); a wrong claim left is Phase 2's to find (SI-083); `incomplete` blocks Done only for records not yet written.

## SI-035: No required review: second-reader checks were improvised by the session

**Skill:** conventions sections 0 (workers) and 5 (evidence), every skill's steps and "Done means"
**Run:** ext4 Phase 1, check rounds 1 and 2, 5 December 2026

**Observed.** The skills ask for citations but not for anyone to check them. The ext4 session added check rounds on its own:
- round 1 found 5 wrong citations in 472 (state and directory areas);
- round 2 read 551 citations and found none invented, but found wrong dates, a wrong function name, and claims that said more or
  less than the cited code.
Invented sources are rare by now; the usual mistake is a real citation with a slightly wrong claim on it. Only an independent reader
catches that.

**Why it matters.** SI-034: nobody can check the corpus by hand. Review has to be part of every step, with a measured error rate,
not something a session may or may not think of.

**Decision (user, 5 December 2026).** Review rounds with fresh agents are part of the skills, using small models (Haiku).
- **Mechanical checks first, on every record (scripts, no model):** the citation's file exists at the tag and contains the quoted
  text near the cited line; `since` recomputed by `git log -S` and `git describe --contains` matches; extractor counts match an
  independent count. A citation carries a short `quote` for this.
- **Review round after every worker step that writes records** (discover areas, version-survey checkpoints and decisions,
  invariants lists, and Phase 2 outcomes): a fresh Haiku agent per batch receives only the record and the cited source text,
  never the worker's notes or reasoning, and answers per claim: `agrees`, `disagrees` (what the source says instead), or
  `cannot tell` (what is missing). Small batches (about 20 claims) so the agent reads each source.
- **Disagreements are settled by a mid-tier model** (Sonnet), which reads both sides and the source, and either corrects the
  record or overrules the reviewer. A Haiku verdict alone never changes a record. `cannot tell` counts as incomplete (SI-034).
- **Each round reports its error rate** per area and per worker, and the round's counts go in the Done means.
- **Redo threshold (user):** 1% of a worker's claims, counting confirmed errors (after the Sonnet step).
  - At or below 1%: fix the flagged records only.
  - Above 1%: a fresh worker redoes the whole unit from the brief, without seeing the first output. A script diffs the two
    versions claim by claim. Claims that agree stand. Claims that differ go to the Sonnet step with both versions and the source.
  - The diff is the measurement: if the redo matches the corrected first version, the first worker's errors were isolated and
    the unit is done. If the redo differs widely, the brief or the step is at fault; that is reported as a skill issue, not
    retried again.
  - Each round records which path it took and the agreement rate, so error rates per step can be compared across runs.

## SI-036: Model split not explicit: orchestrator model unnamed, dispatches could inherit Opus

**Skill:** conventions section 0 ("Models and parallelism"), corpus-pipeline
**Run:** ext4 Phase 1; raised by the user, 5 December 2026

**Observed.** The ext4 session named a model on every dispatch (244 Sonnet, 27 Haiku, no Opus), but the skills only gave model
tiers. They did not say that the orchestrator is the one Opus session, that a dispatch without a model inherits the orchestrator's,
or how far to push work down to Haiku.

**Decision (user, 5 December 2026).** One Opus session coordinates; many small-model workers (Sonnet, Haiku) do the work.
- The orchestrator is the only Opus session and does no unit work. Every dispatch names its model; no Opus workers.
- Haiku for every step with a clear rule and a checkable answer (reviews, triage, gap filling); a step moves from Sonnet to Haiku
  when its review rounds show Haiku meets the 1% rule.
- Many small units, up to 15 at once with the queue kept full; a step's summary reports units per model.

**Revised 2026-12-12 (user, after Fable's review):** same as SI-100 item 5: Opus sessions for decisions; the queue loop runs on Sonnet.

## SI-037: Record shapes and checks assume an open-source Linux driver with git history

**Skill:** conventions (layout, sources, citations), corpus-invariants (record), corpus-discover (steps 1 and 2),
corpus-version-survey, `lint-catalog.py`, `check-citations.py`
**Run:** review before ext4 attempt 2, 5 December 2026

**Observed.** The skills are written generically with ext4 as the example, but some parts assume a Linux driver with source:
- the invariant record has a `kernel` field, though for NTFS or ReFS the official driver is Windows' `ntfs.sys` or `refs.sys`;
- `check-citations.py` resolves every citation to a file and line in a git tree at a tag. Closed drivers have no source: their
  citations are documentation (for example MS-FSCC), vendor tool output, or observed behaviour on a recorded OS build;
- `since` and the version survey assume `git log -S` and `git describe`;
- discover's extractors assume C headers.

**Why it matters.** The first closed-source filesystem would fail every check, or the run would invent a way round it.

**Decision (user, 5 December 2026).** Move to a generic representation now, before attempt 2 writes 400 invariants:
- The invariant record names the `driver` and the `checker`, not the kernel.
- Every source, git or not, sits in the source cache as text files under `<name>/<version>/`: a git tree at a tag, or a document
  converted to text at its published version. A citation is always `path:line` plus a quote, so one checker covers both.
- Behaviour observed by running an official program on a recorded OS build is committed as a transcript in
  `catalog/<fs>/observations/`, and cited like a source file.
- Without history, `since` comes from dated documentation or observation on successive OS builds; the version survey's checkpoints
  are those builds.
- Discover's anchor lists for a closed driver are extracted by script from the documentation's tables and the vendor tools' output.
- **Addition (user, same day): history that is not all in git.** A driver's git history can start after the project did (Linux's
  starts at v2.6.12-rc2; ext4 attempt 1 cited that first commit 13 times as `<= v2.6.12`), or a project may publish only release
  tarballs. Sources gain a third kind, the release archive, and each git source records `history_from`. A symbol in the first commit
  gives `since: "<= <history_from>"`, unless the cut-off is older; then the archives in between are searched, oldest first, and the
  version survey reads those releases from archives.

## SI-038: debugfs's ordinary commands are not covered by the definition of a writer

**Skill:** conventions section 3 ("Writers"), corpus-discover (step 1, `sources.json` writers)
**Run:** ext4 Phase 1 attempt 2, 6 December 2026

**Observed.** "Writers" excludes a manual field edit (`debugfs set_super_value`, `set_inode_field`, `feature`) but says nothing
about debugfs's other commands. The orchestrator listed debugfs's file operations (`write`, `mkdir`, `symlink`) as writers in
`sources.json`; the journal worker also counted `journal_open` / `journal_write` / `journal_close`. The session had to ask.

**Decision (user, 6 December 2026).** debugfs is an official writer: users do run it, so its forms will be met, and it can write
forms nobody else writes. Its file and structure commands and its `journal_*` commands are writers. Raw field edits (`set_*`,
`modify_inode`, `zap_block` and the like) stay excluded: they are how Phase 2 makes invariant breaks and `reader-only` cases.

**Proposed change.** Conventions section 3: name debugfs's commands as writers and keep raw field edits as the exception, with the
general rule behind it (a command that builds a structure through the tool's own library code is a writer; a command that sets bytes
or fields the user names is an edit).

Applied in c6cb255 (conventions section 3, brief template, DESIGN).

## SI-039: No rule for a form first written by an unofficial tool and then kept by the official driver

**Skill:** conventions section 3 ("Where a form goes"), corpus-discover (step 3)
**Run:** ext4 Phase 1 attempt 2, quota area

**Observed.** The older quota-file forms (vfsold, vfsv0, vfsv1) were recorded as `hypothesis`. Their files are created by
`quotacheck` from quota-tools, which is not an official writer; the kernel then reads and updates them. The table in "Where a form
goes" covers "an official writer produces it" and "no writer", but not "an unofficial tool creates it and the official driver
maintains it". The orchestrator put it on the review list instead of deciding.

**Why it matters.** The status decides how Phase 2 builds the form (by the driver, or by a field edit or foreign tool) and whether
`since` and `written_by` can be filled at all.

**Proposed change.** Add a row: when the official driver writes the form only after another program created it, the case is
`reader-only` for its creation, with `written_by` ranges for the driver's updates; Phase 2 creates the starting file with the
foreign tool or by a field edit and records which. **Decision (user, 7-8 December 2026):** as proposed.

## SI-040: The predecessor driver is a writer but not in the source paths

**Skill:** corpus-discover (step 1 paths list), conventions section 3
**Run:** ext4 Phase 1 attempt 2, xattr area

**Observed.** Conventions say the in-tree ext3 driver is a writer up to its removal in v4.3. The ext4 paths list has no `fs/ext3/`,
so the xattr worker cited `fs/ext3` files at v2.6.12-rc2 through `git show`, outside `sources.json`. `check-citations.py` and the
coverage check do not see those files.

**Proposed change.** Step 1: each writer named in "Writers" brings its source paths, with the tag range in which they exist
(`fs/ext3/` until v4.3, `fs/ext2/` if ext2 counts). Paths that exist only at older tags are fetched at the checkpoint tags.
**Decision (user, 7-8 December 2026):** as proposed; coverage of a predecessor writer's source is limited to the files that write on-disk structures.

## SI-041: The source path list is found one missing header at a time

**Skill:** corpus-discover (step 1), conventions section 5 (SI-030 procedure)
**Run:** ext4 Phase 1 attempt 2

**Observed.** The SI-030 procedure worked: workers reported files outside the paths and the orchestrator fetched them. It happened
at least seven times during research: `fs/ioctl.c`, `include/uapi/linux/fsmap.h`, `fs/file_attr.c`, `kdev_t.h`, `highuid.h`,
`kernel/sys.c`, `uidgid.h`, `dqblk_qtree.h`, plus an `SB_ENC_*` header still unresolved. Each one left records incomplete and cost
a follow-up dispatch; the ioctls list first ran with a fallback and had to be redone.

**Proposed change.** Step 1: after the paths are fetched, a script follows `#include`s from the driver's own files one level
(project headers only, not libc) and lists the headers not yet in the paths; the orchestrator adds them before research starts.
Same for call targets the extractors already know (ioctl dispatch, VFS helpers). **Decision (user, 7-8 December 2026):** as proposed.

## SI-042: Extractors that fail loudly at old tags have no way to say "did not exist then"

**Skill:** corpus-discover (step 2), corpus-version-survey (step 4)
**Run:** ext4 Phase 1 attempt 2

**Observed.** After SI-031 the extractors fail at old tags instead of reporting ABSENT, as intended. At the v2.6.28 / v1.41.0 cut-off
several now fail because whole files did not exist yet: `fs/ext4/fast_commit.h`, `fs/ext4/mmp.c`, `ext4_acl.h`, the jbd2 feature
list, `misc/mke2fs.conf.in`; others parse a different table (`problem.c` pass ranges, mount options before `ext4_mount_opts`,
`EXT4_STATE` defines). The session listed them for a "fix pass" in the version survey.

**Proposed change.** Extractors declare, per input file or table, the tag from which it is required. Before that tag a missing input
yields an explicit "not present at <tag>" row backed by a `searched` entry (the file list at that tag), not a failure and not a
silent ABSENT. A different table at an old tag still fails until the extractor handles it. **Decision (user, 7-8 December 2026):** as proposed.

## SI-043: Anchor-list line numbers are not checked

**Skill:** corpus-discover (step 2 self-checks), `check-citations.py`
**Run:** ext4 Phase 1 attempt 2

**Observed.** The jbd2 struct-fields list had wrong line numbers in its `ref` column; the journal and fast-commit workers found it
while citing. The anchor-map ref columns were also off by one column. The extractor's self-check compares counts, not refs.

**Proposed change.** Every anchor and invariant list has a `ref` and a symbol on each row, and `check-citations.py` (or a list mode
of it) checks that the symbol is on the cited line. Run it as part of each extractor's done check. **Decision (user, 7-8 December 2026):** as proposed: rows carry ref and symbol; a list mode of check-citations verifies the symbol is on the cited line, as part of each extractor's done check. (Rejected alternative: drop line numbers and resolve from the symbol.)

## SI-044: No scheme for references between research areas

**Skill:** corpus-discover (steps 3 and merge), conventions section 2 (IDs)
**Run:** ext4 Phase 1 attempt 2

**Observed.** Areas wrote `ref:<area>/<description>` placeholders for cases owned by other areas. At the first dry-run merge 146 were
unresolved, later 257, partly because the owning area had not run and partly because the descriptions did not match the other
area's wording. Resolving them took a Haiku mapping step before anything could merge.

**Proposed change.** Before research, a short script-built list of shared topics with an owner area and a reserved ID each (from the
anchor lists, which already name the items). Workers reference the reserved ID; a reference to anything not on the list is reported
as a new shared topic. **Decision (user, 7-8 December 2026):** counterproposal: no reserved IDs. Each `ref:` placeholder becomes a gated queue item for the owning area; the merge refuses to finish while any is open. The driver script (SI-068) runs them as units.

## SI-045: The anchor-map key is too coarse

**Skill:** corpus-discover (step 5 mapping), `unmapped_anchors.py`, merge scripts
**Run:** ext4 Phase 1 attempt 2

**Observed.** Tool-option lists repeat the item (`mkfs.ext4:-O`) with different values. Keying the anchor map on the item alone made
several areas map the same key, produced merge conflicts, and gave 1,273 and then about 2,150 near-duplicate case pairs, nearly all
noise. The session switched to an `item|group|value` key mid-run.

**Proposed change.** Conventions: the anchor key is `item|group|value` (empty parts allowed) for every list; extractors emit it as a
column and the map and checks join on it. **Decision (user, 7-8 December 2026):** as proposed: one `item|group|value` key for every list.

## SI-046: A worker deleted a file it did not create

**Skill:** _shared/brief-template.md, conventions section 0 (workers)
**Run:** ext4 Phase 1 attempt 2, struct-fields-shared extractor

**Observed.** The worker deleted a stale `$TEMP/old.tsv` it had not created. Harmless here, but the same pattern as SI-025 (a worker
clearing a shared folder). The brief says workers write only to their own folder; it says nothing about deleting.

**Proposed change.** Brief template: a worker creates, changes and deletes files only in its own unit folder and its own temporary
folder (`.corpus-work/<fs>/<step>/<unit>/tmp/`); it never removes anything else, and reports a stale file instead. Accepted (user, 6 December 2026: "fix the generic stuff first"); applied in 7f14343.

## SI-047: Merge scripts fail on Windows when the target file is open

**Skill:** conventions section 1 (kept scripts are portable), merge scripts
**Run:** ext4 Phase 1 attempt 2

**Observed.** `os.replace('cases.jsonl.tmp', 'cases.jsonl')` failed with `PermissionError: [WinError 5]` while another process had the
file open (a worker reading it, or an indexer). Nothing was lost, but the merge stopped.

**Proposed change.** Kept scripts write atomically with a short retry on `PermissionError`, and the orchestrator runs merges one at a
time (a lock file in `.corpus-work/<fs>/`). Accepted (user, 6 December 2026: "fix the generic stuff first"); applied in 7f14343.

## SI-048: No budget pacing or orchestrator state file

**Skill:** conventions section 0, corpus-pipeline
**Run:** ext4 Phase 1 attempt 2; usage pauses requested by the user, 5-6 December 2026

**Observed.** The run was paused twice for plan usage (weekly 51% to 56% in about 30 minutes at 15 parallel Sonnet workers). It could
pause and resume cleanly only because the orchestrator kept `.corpus-work/ext4/STATE.md` on its own initiative: done, running,
queued, open questions, and an estimate of dispatches left. It also set its own usage stop lines. Neither is in the skills. When the
plan changed, it rightly kept the user's cap until the user confirmed in that session.

**Proposed change.** Section 0: the orchestrator keeps `.corpus-work/<fs>/STATE.md` (done, running, queued, open questions, units per
model, dispatches left by step) and updates it after each merge. When the user gives a budget, it checks usage before each batch,
stops dispatching at a margin below the limit, lets running workers finish, and reports. It finishes and merges areas before
starting new ones when the budget is tight. Accepted (user, 6 December 2026: "fix the generic stuff first"); applied in 7f14343.

## SI-049: Worker coverage records are lost when a worker's context is compacted

**Skill:** corpus-discover (coverage), _shared/brief-template.md
**Run:** ext4 Phase 1 attempt 2, layout area

**Observed.** The layout worker's context was compacted mid-unit; it reconstructed its READ ranges from memory afterwards, so the
coverage record for the layout files cannot be trusted and has to be rechecked.

**Proposed change.** Brief template: a worker appends each read range to `log.md` as it reads, not at the end. The coverage check
reads the log. Accepted (user, 6 December 2026: "fix the generic stuff first"); applied in 7f14343.

## SI-050: A finished worker re-sends its report

**Skill:** conventions section 0 (orchestrator)
**Run:** ext4 Phase 1 attempt 2, quota area

**Observed.** The quota worker sent the same final report three times. Each copy woke the Opus orchestrator for a turn with nothing
new. Minor cost, but at 15 workers it could add up.

**Proposed change.** Brief template: the worker ends after its final report and writes `DONE` in its unit folder. The orchestrator
ignores repeat reports from a unit marked done. Accepted (user, 6 December 2026: "fix the generic stuff first"); applied in 7f14343.

## SI-051: Closed-driver Phase 1 read the session's own machine as a source

**Skill:** conventions section 1 ("Observations", "Sources"), corpus-discover, corpus-version-survey, corpus-invariants, brief template
**Run:** VHDX Phase 1 attempt 1, 6 December 2026

**Observed.** The writers worker took `Get-Help New-VHD` and diskpart usage from the session's own Windows as observations, and the
skills allowed it: they described observations as "an official program run on a recorded OS build" without saying where. The host's
build, installed features (the Hyper-V module), downloaded help and SDK headers are unrecorded and differ between contributors.

**Decision (user, 6 December 2026).** "Can we somehow do analysis without relying on this windows's inner workings?" Yes: Phase 1
reads published documents only, at a recorded version. Nothing on the session's machine is run, queried or read as evidence. Official
programs are observed in a VM with a recorded OS build, from Phase 2 on; a claim only an observation could settle is `incomplete` and
listed for Phase 2. Applied in e2efa86.

**Revised 2026-12-12 (user, after Fable's review):** one exception at pre-flight, closed writers only: a script unit builds each
default base on the standard build host and dumps its structure offsets into a trace marked observed (`traces/base-<writer>.md`).
Reader and checker behaviour stays for Phase 2.

## SI-052: A worker ran a program that needs elevation, prompting the user

**Skill:** conventions section 0 (workers), brief template
**Run:** VHDX Phase 1 attempt 1, 6 December 2026

**Observed.** The writers worker ran `diskpart` to capture its usage text. diskpart always requires elevation, so each run raised a
UAC prompt on the user's screen. The brief forbade creating disks but not elevated or interactive programs.

**Decision (user, 6 December 2026).** Accepted with SI-051. Workers run nothing that needs elevation or an interactive answer; such a
step is reported, not attempted. Applied in e2efa86.

**Revised 2026-12-12 (user, after Fable's review):** narrowed: no prompts ever, but the standard build host may be set up once by a
person so the unit's account can run the format's reader and checker (a VM, or membership of Hyper-V Administrators).

## SI-053: Phase 1 does not start by naming the authoritative source of the format

**Skill:** corpus-discover (step 1)
**Run:** VHDX Phase 1 attempt 1; raised by the user, 6 December 2026

**Observed.** Step 1 went straight to listing sources and paths. For VHDX the session gathered seventeen sources (the specification's
revisions, errata, SDK headers, documentation repositories) without first saying which one decides the format.

**Decision (user, 6 December 2026).** "The Phase 1 skill should lead with identifying the authoritative source of the format." Step 1
now starts by naming it, as `authority` in `sources.json`: the driver's code for an open driver (documentation describes, code
decides; a difference is a finding), the vendor specification for a closed one. Other sources support it. Applied in 9ff33cb.

## SI-054: A specification's errata and revisions were treated as separate sources

**Skill:** conventions section 1 ("Sources")
**Run:** VHDX Phase 1 attempt 1

**Observed.** The VHDX `sources.json` listed MS-VHDX ten times (once per revision), the errata page and the 2012 v1.0 download as
separate entries.

**Decision (user, 6 December 2026).** The errata are "the same as the source of the spec, just more (minor) revisions". One entry
with a `revisions` list, each fetched to its own folder; cite the revision that states the claim; an erratum supersedes the text it
corrects; the revision history dates changes for `since`. Applied in 9ff33cb.

## SI-055: Closed-driver behaviour only observation can show would block Done

**Skill:** conventions sections 3 and 5, corpus-discover, corpus-invariants, corpus-version-survey, brief template, `lint-catalog.py`
**Run:** VHDX Phase 1 attempt 1

**Observed.** After SI-051 a claim only observation could settle was `incomplete`, and `incomplete` blocks Done. For a closed driver
much of what it does with a broken volume is undocumented, so Phase 1 could never finish.

**Decision (user, 6 December 2026).** "On what Windows does... that's best effort." Such claims go in a new `observe` list, and a
driver or checker entry waiting on one has the action `unobserved`. Neither blocks Done. Phase 2 observes what it can on a recorded
OS build; the rest is listed in the report. `lint-catalog.py` checks the `observe` shape and that `unobserved` has an entry. Applied
in 9ff33cb.

## SI-056: The 1% review rule cannot be met, and redos do not converge

**Skill:** conventions section 0 ("Review rounds", steps 3 and 4), corpus-pipeline, `_shared/brief-template.md`, review packet tooling
**Run:** ext4 Phase 1 attempt 2 and VHDX Phase 1 attempt 1, 6 December 2026

**Observed.** Both runs measured the confirmed error rate per unit: settled reviewer-right verdicts over all verdicts.

- **ext4.** The round-1 cases review found 436 confirmed errors in 13,250 claims (3.29%); 31 of 35 areas were above 1%, and so was
  every invariant area (1.67% to 5.86%).
  - Redos from the same brief left every area above 1% (state 2.93% to 1.70%, blockmap 4.40% to 1.13%, convert 2.26% to 1.49%), and
    alloc got worse (2.53% to 7.90%).
  - Redo analysis: the rate fell only because redo workers cited more lines. On non-citation claims it rose from 6.0% to 8.6%.
  - Only 15 of 76 redo errors repeated a first-round error.
  - 31% of confirmed errors came from rules the worker never had: reviewer rules, sweep items and user decisions made after the
    brief was written.
  - A pilot alloc redo had one shared rules file and four mechanical gates (`check-citations`, `lint-catalog`, `check_labels`,
    `check_dates`). It gave 5.16% against 9.98%, and covered 32 records against 52.
  - Record by record, a redo matched the old area on only 28% of claims, so it cannot verify the old work.
  - Details: `.corpus-work/ext4/conundrum-review-rate.md` and `review/redo-analysis/report.md`.
- **VHDX.** Round 3 briefs carried 17 lessons drawn from 558 settle decisions (`error-causes/lessons-r3.md`).

  | Area | Round 1 | Round 2 | Round 3 |
  |---|---|---|---|
  | Invariants (layout, log, metadata, bat) | 2.3-11.9% | 1.4-10% | 0-2.2% |
  | Cases (layout, bat, diff) | 25-35% | 9.7-19% | 1.8-2.6% |
  | Cases (log, metadata, ops) | 8.5-30% | 4.5-20.6% | 5.3-6.2% |

  - Nine areas ended above 1%.
  - About 8 of the 40 round-3 case corrections were flip-flops: a claim round 2's settle had fixed, which round 3's independent
    rewrite stated again and the reconcile let back in.
  - Two Haiku reviewers wrote no verdicts at all, because their packets ran to 4,500 and 4,800 lines with source excerpts repeated.
- **Both runs.** What remains is nearly all one class: a claim presented as documented, or as code-backed, when the cited line does
  not say it. That covers form and effect text, scope that is too broad, and prerequisites that are not needed. Review plus settle
  catches these, so the settled records are much better than the measured rate. But the rate the 1% rule judges is the worker's first
  pass.

**Why it matters.**
- As written, the rule asks for redo after redo with no convergence. It also loses coverage, because each fresh worker splits the area
  differently.
- It weighs a missing second citation the same as a wrong rule.
- It has no stopping point. Both runs stopped on a user decision instead: ext4 with "No more redos. Record the conundrum.", VHDX after
  round 3.

**Candidate directions (not decided):**
1. Freeze settled claims, so a later round or a reconcile cannot reintroduce them.
2. After round 1, run gates, a sweep by defect class and a re-review of changed claims only, instead of full redos. ext4 adopted this.
3. Make the main class checkable by script: each claim names the phrase it rests on, and a check confirms the phrase is in the quoted
   line.
4. Judge the settled result, not the first pass: a second review sample of settled records, with errors graded by severity, a cap on
   rounds, and "no open high-severity error" in place of "below 1%".
5. Report errors per record and the non-citation rate alongside the overall rate.
6. Keep one shared rules file for worker, reviewer and settler, and send rules settled mid-run to running workers as an addendum.
7. Packets: one copy of each source excerpt, a size cap, retired records left out or shown with their reason and target, and verdicts
   checked for shape as they are written.

**Decision (user, 7-8 December 2026):** never redo a whole area. User: "If we went at a lower detail and said 'fix these 4 cases only', then we can have at most 4 new errors." A fix unit gets an explicit list of records (or claims); a script rejects any change outside the list; only changed claims are re-reviewed. Also adopted: direction 1 (freeze settled claims), 3 (claim names its phrase, checked by script; see SI-065), 5 (per-record and non-citation rates), 6 (one shared rules file, addenda to running workers), 7 (packet size and one copy per excerpt). Direction 4 replaced by SI-058 and SI-082.

**Note (2026-12-12, Fable's review):** every fix unit, audit fix units included, is re-reviewed once and can run the scripts (Bash) it needs; ext4 wave 5 `a5fix-1` was an exception to correct.

## SI-057: The checks start one git process per citation

**Skill:** `tools/corpus/common/check-citations.py`, ext4 `since_recheck.py`, conventions section 1 (kept scripts)
**Run:** ext4 Phase 1 attempt 2, 7 December 2026

**Observed.** The citation check on the ext4 cases ran for about 3 hours before the orchestrator stopped it. It started `git show` or
`git cat-file -e` once per citation (about 6,000). Under the load of the run, starting any process on this Windows machine took 1-6 s
(`git --version` 1.1-3.9 s; idle it takes 0.04 s). `since_recheck.py` also ran `git describe --contains` once per commit (3-15 s each).
Worker tool calls slowed from a median of about 1 s to 30-100 s over the run, so Sonnet units took 2-5 hours instead of 30-60 minutes.
A global PreToolUse hook that started four processes per tool call, and five orphaned watcher loops from the watching session, added to
the load.

**Change.** `check-citations.py` reads each checkout through one long-running `git cat-file --batch` (same output on a sample and on a
deliberately broken copy, 21 s to 0.9 s idle); `--searched-sample` fixed. `since_recheck.py` uses one `cat-file --batch-check` per
checkout and one bulk `git name-rev --peel-tag --name-only --tags` (7x faster; one false mismatch from describe's date cutoff gone).
Rule for kept scripts: never one process per record; batch git; cache file text.

Applied to check-citations.py (f4a3946). since_recheck.py changed in the ext4 tree, not yet in the skills (see SI-066).

## SI-058: The catalog's correctness is never measured

**Skill:** conventions section 0 ("Review rounds"), corpus-pipeline; extends SI-056
**Source:** Fable method review of both runs, 7 December 2026

**Observed.** The 2-6% rates are first-pass errors as seen by Haiku reviewers whose own miss rate is unknown. Evidence that it is
material: sweeps found 297 further field fixes in ext4, many beside defects reviewers had marked `agrees`; 11% of reviewer disagreements
were overruled; 141 verdicts were `cannot tell`.

**Proposed change.** Replace the 1% rule and whole-unit redos with a measured residual:
- seed known errors per packet by script (wrong release, flag class, widened scope, swapped action, drawn from the measured cause table);
  the catch rate per field class is reviewer recall, and decides Haiku or Sonnet per class;
- a blind re-derivation audit of the settled catalog: a Sonnet auditor gets the stub question and the source only, answers in the
  structured field, and a script compares; stratified by field class, graded S1 (test wrong) / S2 (build metadata) / S3 (cosmetic);
- acceptance: no open S1 and a 95% upper bound of at most 1% on S1 (about 300 sampled claims with none found); S2 and S3 reported.
Agrees with SI-056 directions 1, 2, 4-7. **Decision (user, 7-8 December 2026):** seeded errors are a few one-off calibration tests used to improve the skills (what reviewers catch, per field class, decides models and packet design), not a gate inside every run. No per-run blind audit with a statistical bar; quality per run is bounded by SI-082's fixed passes and limits.

**Revised 2026-12-12 (user, after Fable's review):** still not per run, but the seeded calibration runs once now: a script plants
about 20 known errors in a copy of one area and counts what the auditors and step 4's in-unit check catch. Action to run.

## SI-059: Models write fields a script can derive

**Skill:** conventions section 3, corpus-discover (new step 2b), lint; tooling
**Source:** Fable method and tooling reviews

**Observed.** About 60% of the 563 classified ext4 errors are in fields a script can compute or check from a table: `since` and
`written_by` dates (171), `version_signal` (42, ruled on three times mid-run), citation labels (116). Writer names: 280 distinct
strings in ext4, 34 in VHDX ("New-VHD" and "Hyper-V PowerShell New-VHD").

**Proposed change.** Build a writers table (program or option to first release, by pickaxe; for spec-only formats to first documented
revision) as discover step 2b, before research, reviewed in full by Sonnet, committed as `catalog/<fs>/writers.tsv`. Workers record
the writer and option with a citation; a script derives `since`, `written_by.from`, `version_signal` and labels, and checks writer
names against `sources.json`. Settle first which rule holds: `since == written_by[0].from` (since_recheck) or the earliest `from`
(check_dates); 99 ext4 cases differ. **Decision (user, 7-8 December 2026):** as proposed. Rule settled: `since` = the earliest `from` across all writer ranges, and `written_by` ranges are sorted by `from`, so since_recheck and check_dates agree.

## SI-060: Scope rules are decided mid-run

**Skill:** corpus-pipeline, corpus-discover (new step 0), new `_shared/rules-template.md`; extends SI-056 direction 6
**Source:** Fable method review; ext4 and VHDX runs

**Observed.** Writer definition (SI-038, SI-039, SI-040), reserved fields, `since` for reader-only forms and partial checks, default
options in `requires`, container formats, `version_signal` and the migrated-volume rule were all settled while work ran, then
re-applied across finished areas (5% of ext4 cost). 31% of confirmed errors came from rules the worker never had. Two scope questions
were still open at the end of ext4 (SB-360/361 reserved fields, container formats).

**Proposed change.** A pre-flight pilot: run two areas end to end (one structural, one tool-heavy), harvest rules and gates, ask the
user every scope question at once, then freeze one versioned rules file for worker, reviewer and settler. Seed the template from VHDX
`lessons-r3.md` (mostly format-generic). Later changes are scripted migrations with re-review of changed claims only; the orchestrator
makes no rulings mid-run. **Decision (user, 7-8 December 2026):** user asked for a sharper scope so that naming a format implies it. Adopted a default scope in conventions plus a short pilot for format-specific exceptions, then one frozen, versioned rules file for worker, reviewer and settler; later changes by scripted migration with re-review of changed claims only; the orchestrator never rules. Default scope of Phase 1 for <format>: (1) IN: every on-disk form a reader can meet in an image, whoever wrote it (official driver and tools, predecessor drivers of the same format, peer writers) and crash, interrupted-operation and corrupt states; (2) IN: volumes migrated or converted from an older version of the same format; (3) OUT: any other format that wraps or carries it (qcow2, e2image, Android sparse, a container holding a filesystem), each its own run; a format's payload is opaque blocks (see SI-075); (4) OUT as cases: writer behaviour a reader cannot observe (allocation policy, ordering, timing), kept in a writer-recipe list for Phase 2; (5) reserved or unused fields: one invariant per field group, never a case per value; (6) time: from the first release that could write the format to the pinned latest; (7) anything else is a question for the user, record `incomplete` until answered. This answers the two open ext4 questions: container formats out; SB-360/361 become one invariant.

**Note (2026-12-12, Fable's review):** a pre-flight answer the user delegates is marked "(orchestrator, delegated by the user)" and is a user ruling; an orchestrator's inference (as SI-080's codec placement) goes to the user as a question at the next pre-flight or report.

## SI-061: Enumeration and elaboration are one step

**Skill:** corpus-discover (steps 3-5), corpus-invariants (step 2); relates to SI-044, SI-045
**Source:** Fable method review

**Observed.** One worker both finds the forms and fills every field. Nothing measures recall (what was never listed); a redo matched the
old area on only 28% of claims, so a second derivation could not be compared; 257-293 `ref:` placeholders had to be mapped.

**Proposed change.** Enumeration produces stubs (ID, one-line form, anchor keys, one key citation), done twice independently with
different slicing (by anchor list and by source file) and unioned by script: the difference measures recall. Elaboration fills
fixed-ID stubs in units of 10-15 records and runs the gates before `DONE`. Anchor key `item|group|value` fixed before work (SI-045).
About +10% production cost. **Decision (user, 7-8 December 2026):** as proposed: enumerate stubs twice with different slicing, union by script (the difference measures recall); elaborate fixed-ID stubs in units of 10-15 records with gates before DONE.

## SI-062: The catalog transcribes the sources but does not ask what a reader gets wrong

**Skill:** conventions section 3 ("Where a form goes", retirement), corpus-discover, corpus-invariants
**Source:** Fable VHDX audit, 7 December 2026

**Observed.** VHDX is accurate field by field (no wrong byte-level claim found), but incomplete as a reader test plan. The rule "record
only forms a cited sentence names or a documented writer produces" removed or never created the cases where readers fail: dirty log on
a read-only open or in a parent of a chain; a log entry split across the ring end; one bad region table copy; multi-level chain
resolution (middle disk not present or partial, child larger than parent, mixed block sizes, 4K sectors); `parent_linkage2`;
malformed locator and metadata tables; truncated files; VirtualDiskSize extremes; non-zero reserved slack; chain cycles; nearly all
cross-feature combinations. Estimate: 40-50 cases and 10-12 invariants missing. Retirements for "no documented writer" lost reader
coverage (LOG-024, LOG-032, PLOC-006/011/013). About 30 of 218 cases are operation or observation placeholders with no on-disk form
(MIRROR-001..004, TYPE-005/006/007, STATE-005, COMPACT-004/005, RESIZE-005/006, CONVERT-005); about 8 duplicate pairs.

**Proposed change.** Add a reader-driven step after research: per structure, list what a reader must decide (each field's range,
each redundancy, each chain or replay path, each pair of interacting features) and make a case or invariant for each, built by a
field edit when no writer produces it (status `reader-only`). Retire a form only when no reader could meet it, never for lack of a
writer. Cases must name an on-disk form; operations and observations go to a writer-recipe list. **Decision (user, 7-8 December 2026):** as proposed.

## SI-063: check-citations passes things it should not

**Skill:** `tools/corpus/common/check-citations.py`
**Source:** Fable tooling review

**Observed.**
- A negative search whose pathspec matches no file passes: `git grep` exits 1, read as "no match". A typo in `paths` passes forever.
- When `<name>/<tag>/` is a checkout, the file on disk is read, not the blob at the tag; a moved or edited checkout verifies against
  the wrong text.
- Window ±5 lines with substring match and no minimum quote length: 584 of 8,328 ext4 quotes are under 20 characters (`-Fixed`,
  `not_equiv = 1;`). In one-paragraph-per-line documents ±5 lines spans 11 paragraphs.
- The `result` field is never read; prose after "no match" goes unchecked. Range refs (`path:10-20`) read as line 10.
- Commit citations: only existence is checked, not `at` or the quote. `at` is not checked against `sources.json`.
- Two regex dialects (ERE for git, Python `re` for documents), both case-sensitive.

**Proposed change.** `git ls-tree` each search path first; always read the blob; window 0 for documents and a minimum length or
uniqueness rule for quotes; exact `result`; ranges; commit `at` = first release and quote in message or diff; `at` must be a known
tag or revision. **Decision (user, 7-8 December 2026):** as proposed (all fixes).

## SI-064: lint-catalog has vacuous and missing checks

**Skill:** `tools/corpus/common/lint-catalog.py`
**Source:** Fable tooling review

**Observed.**
- The version-citation check passes any `at` (`VERSIONED` matches `v7.3`, `8.0`, section numbers): 1,018 of 1,018 ext4 and 313 of 313
  VHDX passed.
- `'[^']*'` pairs apostrophes, hiding text between two possessives from the hedge scan (VHDX-INV-META-010 hides "may"); "largest
  possible" fires as a hedge.
- No cross-record checks: duplicate IDs, sort order (ext4 `cases.jsonl` is not sorted), links to missing or retired records,
  `supersedes`/`superseded_by` reciprocity (2 broken in ext4), `moved_to` as an ID (4 VHDX free text), `interacts_with` symmetry
  (1,608 ext4 and 576 VHDX one-way). A non-object JSON line crashes it.
- No format check on `since`/`from` (VHDX has free-text `since`), `requires` options not checked against the tool-options anchors,
  `startswith(PRODUCIBLE)` accepts any suffix, ledger schema unknown (`recorded_as` vocabulary drifted between decide units).
- Effect words are not checked against action classes: all 359 VHDX actions are `unobserved`, yet 32 invariants say repair and 20 say
  refuse.

**Proposed change.** Fix the version-citation rule (a commit ref, or a citation whose `at` equals the `since` release); quote-aware
hedge scan; a file-level pass for IDs, order and links (auto-mirror symmetric links); enums for `since`, `basis`, `version_signal`,
`recorded_as`; ledger schema; effect-word vs action leads. **Decision (user, 7-8 December 2026):** as proposed; symmetric links are mirrored automatically.

## SI-065: Nothing checks that the quote supports the claim

**Skill:** new `tools/corpus/common/check-support.py`, conventions section 3; SI-056 direction 3
**Source:** Fable tooling and method reviews

**Observed.** The largest error class in both runs is a claim the cited line does not say. A probe: hard tokens (numbers, hex,
UPPER_SNAKE, snake_case, CamelCase) in `name`, `logical_effect`, `rule` and `break.how` absent from every quote and ref symbol of the
record: VHDX cases 52 of 521, VHDX invariants 9 of 183, ext4 807 of 2,392 (486 records).

**Proposed change.** A lexical gate: every hard token in a claim appears in its quote window or is listed in a `derived` field. Claims
that are only "the cited line says X" go to scripts, not reviewers (about 45% of the 13,250 ext4 reviewed claims). Reviewer packets
are prebuilt with one copy of each excerpt and a size cap so reviewers need no tool calls. **Decision (user, 7-8 December 2026):** as proposed: blocking gate.

## SI-066: The ext4 orchestrator's gates are not shared tools

**Skill:** `tools/corpus/common/`, conventions section 1
**Source:** Fable tooling review; ext4 run

**Observed.** ext4 wrote its own `check_dates.py` + `gitrel.py`, `check_labels.py`, `find_dups` (in merge_cases.py),
`build_writers_table.py` (uncommitted), `since_recheck.py`, `coverage.py`, `unmapped_anchors.py`. They are generic apart from
docstrings and hard-coded bits (`"linux"` as the unprefixed tree, the block-I/O regex, an e2fsprogs directory heuristic).
`since_recheck.py` never recomputes `since` by pickaxe, though conventions section 0 step 1 says it does.

**Proposed change.** Move them to `common/` behind small per-format plug-ins (language scanner for labels: C, rst/markdown, numbered
spec text; a per-format writers table and regex rules for dates). Add a duplicate-candidate tool (name ratio and identical cited-line
sets: ext4 3 groups, VHDX 6 + 10) and a commit check. **Decision (user, 7-8 December 2026):** as proposed. User: include it even though most of it serves open-source drivers.

## SI-067: Spec-only formats have no mechanical anchors or dating

**Skill:** corpus-discover (step 2), corpus-invariants, corpus-version-survey; extends SI-053, SI-054
**Source:** Fable method and tooling reviews

**Observed.** For VHDX, invariants came from model reading; 20 settle decisions were rules that added a clause, 43 break offsets were
wrong, 47 `basis` values. `since` is dated by product name, not by revision: of 2,212 [MS-VHDX] quotes, 249 first appear in revisions
2.0-8.0, on 108 records whose `since` still says "Windows 8" (probe: 0.06 s for 12 revisions).

**Proposed change.** Extract every MUST/SHOULD/MAY sentence and every layout-table row by script as the anchor list; `rule` is the
sentence verbatim; `break` offsets computed from the table row; prose no line states goes to `observe`. Date each quote by the earliest
revision whose text contains it (fuzzy match to separate rewording); `since` from a closed per-revision product list; flag errata that
touch a cited line; a web snapshot cannot be the only support for `since`. **Decision (user, 7-8 December 2026):** as proposed.

## SI-068: The orchestrator runs the queue in its own context

**Skill:** conventions section 0, corpus-pipeline; extends SI-048
**Source:** Fable method review; ext4 run

**Observed.** ext4 `STATE.md` reached about 150 KB, mostly one line per review batch (188 batches). The orchestrator reached 85%
context, misread an ID range as free (7 collisions warned by message), and twice dispatched a second writer into a folder already in
use (ledger settle on resume). A reserved-fields question was held for hours without being asked.

**Proposed change.** A driver script owns the queue, per-unit locks, tallies and gate runs; the orchestrator reads one table per step
plus exceptions and spends its context on pre-flight, the rules file and the audit. A unit folder refuses a second writer. Questions
are asked when raised. **Decision (user, 7-8 December 2026):** as proposed. User note: the driver and small units set a natural limit on speed, and may also carry SI-044's gated cross-reference items and SI-060's scope migrations.

## SI-069: Unit size and machine load are not managed

**Skill:** conventions section 0, `_shared/brief-template.md`
**Run:** ext4 Phase 1 attempt 2, last stretch (6-7 December 2026)

**Observed.**
- Settle and decide units covered 4-5 areas or about 17 change points each and ran 2-5 hours (inv-settle-e 318 min, version-decide
  CP 1-17 235 min); the step waited on the slowest.
- Parallelism was fixed at about 15 regardless of tool-call latency, which grew with load (see SI-057); more workers made each slower.
- A worker's background check ran 3 hours with four leftover processes; watcher loops outlived their monitors.
- A third of active time ran with fewer than 5 workers, because the next step waited on a barrier (whole review round before any settle).

**Proposed change.** One area or about 8 change points per settle/decide unit; pipeline by area (settle an area as soon as its reviews
are back); size parallelism to measured tool latency; workers start no background process that outlives the unit, and the
orchestrator clears leftovers at unit end. **Decision (user, 7-8 December 2026):** as proposed.

## SI-070: Phases 2-4 assume a mountable file tree

**Skill:** conventions section 4 (trigger, proof, `subject`/`control`), corpus-describe sections 2-5, case `applies_to`
**Source:** Fable skills review

**Observed / expected.** For VHD, VHDX, VMDK, VDI, DMG, MBR, GPT, APM, registry hives and WIM there is no `$MNT` to write a subject
into. The logical content of a container is a virtual block map, of a partition table an entry list, of a hive a key/value/security
tree.

**Proposed change.** A `kind` per format in `sources.json` (filesystem, container, partition table, archive, database), each with its
own trigger/proof contract and logical-manifest core. **Decision (user, 7-8 December 2026):** Phase 2 concern. User: Phase 2 will always require mounting (Linux capabilities, Windows with admin, or a Windows VM with disks mounted from outside); "we'll find a way". Priority now: Phase 1 scenarios and cases as close to perfect as possible.

**Revised 2026-12-12 (user, after Fable's review):** decided for image formats before VHDX Phase 2: a trigger is a writer command
or a field edit on a named base, a proof a structure dump plus the reader's and checker's verdicts; `_shared/environments.md` has a
VHDX row (Windows host with the Hyper-V module; qemu-img as the open reader). SI-072 and SI-076 stay deferred.

## SI-071: "One official driver" does not fit formats with peer writers or no origin

**Skill:** conventions section 3 ("Writers", "Where a form goes"), corpus-discover step 1; extends SI-039, SI-053
**Source:** Fable skills review

**Expected.** Rock Ridge is written only by mkisofs/xorriso; MBR has no origin; SquashFS's kernel only reads. For FAT, exFAT, HFS+, UDF
and NTFS the open Linux driver would become the authority and its version would set `since`.

**Proposed change.** `writers` becomes a ranked set with roles (reference writer, common writer, reference reader); "Where a form goes"
keys on the reference reader; an open secondary implementation is citable as observed, never as authority or for `since`. **Decision (user, 7-8 December 2026):** as proposed. User: outside open-source implementations it is best effort: discover the cases, create the images, observe the behaviour.

## SI-072: Seeded random file content defeats compression, dedup and zero detection

**Skill:** corpus-build section 2, DESIGN ("Deterministic file content")
**Source:** Fable skills review

**Expected.** NTFS compression, Btrfs, SquashFS, WIM, DMG chunk types, HFS+ decmpfs, VMDK streamOptimized and zero blocks in
VHDX/VMDK/VDI: writers store incompressible data raw, so every such proof ends `could-not-trigger`.

**Proposed change.** Declared content classes (zeros, short-period, target-ratio compressible, incompressible, duplicate-of(file)),
recorded in the manifest. **Decision (user, 7-8 December 2026):** with SI-070 (Phase 2 build).

## SI-073: No authority class for reverse-engineered formats

**Skill:** corpus-discover step 1, conventions (`basis`); extends SI-053, SI-055
**Source:** Fable skills review

**Expected.** DMG/UDIF, registry hives, HFS+ compression, VDI, VMDK seSparse, WIM LZMS/ESD have no vendor specification. A libyal
document would be named authority and every case marked `specified`.

**Proposed change.** A third authority class `reverse-engineered` with its own `basis` value; such cases need two independent sources
or a Phase 2 observation, and `observe` is mandatory. **Decision (user, 7-8 December 2026):** as proposed. User: everything in Phase 2 is backed by an observation on a running system.

## SI-074: Oracles and environments exist only for Linux and Windows filesystems

**Skill:** `_shared/environments.md`, conventions section 4, corpus-describe section 3; relates to SI-052
**Source:** Fable skills review

**Expected.** HFS+, DMG, APM need macOS; VHDX/VHD the Hyper-V role; VMDK/VDI vendor products; hives a Windows kernel; WIM DISM. VHDX,
VMDK, VDI and hives have no official offline dumper, so a proof worker would write its own parser or use qemu-img/libyal (a third
guess as oracle). `Mount-VHD`, `diskpart`, `sudo mount` clash with the no-elevation rule.

**Proposed change.** An oracle registry per format (tool, pedigree, code shared with the reader under test) and a "sole or third-party
oracle" evidence grade; environment rows for macOS, Hyper-V, VMware, VirtualBox, DISM and media emulation; a pre-elevated build host
that workers call. **Decision (user, 7-8 December 2026):** with SI-070 (Phase 2 environments and oracles).

**Revised 2026-12-12 (user, after Fable's review):** decided for image formats before VHDX Phase 2, with SI-070:
`_shared/environments.md` has a VHDX row (Windows host with the Hyper-V module; qemu-img as the open reader). SI-072 and SI-076
stay deferred.

## SI-075: Layers, views and multi-file images cannot be expressed

**Skill:** case `requires`, plan.json, dataset layout, corpus-describe
**Source:** Fable skills review

**Expected.** Stacks (GPT in VHDX in a differencing chain; DMG holding APM holding HFS+; hybrid ISO); views (ISO primary, Joliet, Rock
Ridge, UDF bridge, El Torito; WIM indexes; Btrfs subvolumes; multisession); file sets (VMDK descriptor and extents; VHD/VHDX/VDI parents
with build-machine paths in the locator; split WIM; hive plus `.LOG1/.LOG2`; external journals).

**Proposed change.** An image is `files[]` with roles; manifests get named `views` (generalising as-is/replayed); cross-catalog
`requires: {"format", "case"}`; a `stack` entry in the plan. **Decision (user, 7-8 December 2026):** partly. Adopted: an image is `files[]` with roles (descriptor, extent, parent, log); containers live in filesystems. Rejected: cross-format stacks and cross-catalog `requires`. User: "restrict our formats to not say anything about their contents. It's opaque blocks. Ext4 may hold a file, which itself is a vhdx. We don't care for our samples." Views within one format (ISO primary, Joliet, Rock Ridge) stay in that format's catalog.

## SI-076: Mastered and read-only formats have no trigger model

**Skill:** conventions section 4, corpus-plan, corpus-build section 4
**Source:** Fable skills review

**Expected.** ISO, UDF, SquashFS, WIM and DMG are built from a staging tree plus tool options; nearly every case is image-wide; the
staging host filesystem limits what can be staged (case collisions, xattrs, device nodes); multisession, VAT and unfinalised UDF need
ordered runs on emulated media.

**Proposed change.** A staging-style trigger (`$STAGE`, an option fragment, ordered steps, pseudo-file definitions) and a
media-emulation environment. **Decision (user, 7-8 December 2026):** with SI-070 (Phase 2 trigger model).

## SI-077: Versions assume release tags or OS builds

**Skill:** conventions (`since`, `written_by`, `version_signal`), corpus-version-survey; extends SI-037
**Source:** Fable skills review

**Expected.** UDF revisions 1.02-2.60, Rock Ridge/SUSP, SquashFS 1.x-4.0 (old ones only from old tools, some big-endian), VMDK across
vendors, hive versions 1.3/1.5/1.6, WIM, DMG: `since` has no dated source, stays `incomplete` and blocks Done.

**Proposed change.** `since` may be a specification revision, or `undated` with a `searched` entry; cut-offs by revision;
`version_signal` extended (signature variant, descriptor key, "required" bits). **Decision (user, 7-8 December 2026):** counterproposal: for formats without release tags, `since` is the format version number written on disk (hive 1.5, SquashFS 4.0, VMDK version 3); software releases are not tracked for them. User: "Our main focus is the disk formats, not a complete encyclopedia on formats."

## SI-078: The invariant vocabulary assumes mount plus fsck

**Skill:** corpus-invariants (actions, Done), `lint-catalog.py` action lists
**Source:** Fable skills review

**Expected.** ISO, SquashFS, VHD, VMDK, VDI, GPT, MBR, DMG and hives have no checker, so "at least one checker entry" is unreachable.
The commonest real behaviour, falling back to a redundant copy (GPT backup header, VHD footer copy, VHDX dual headers, FAT copies, UDF
anchors, hive logs), has no action.

**Proposed change.** Add `uses-redundant-copy` and attach/read-range actions; checker optional with a `searched` "none exists"; for
specifications, shall/must sentences as the invariant anchors (SI-067). **Decision (user, 7-8 December 2026):** as proposed: add `uses-redundant-copy` (and attach/read-range actions); a checker entry is optional when a `searched` entry shows none exists.

## SI-079: Device and reader parameters are missing

**Skill:** plan.json `format`, corpus-describe volume record, DESIGN schema
**Source:** Fable skills review

**Expected.** Sector size (512, 4Kn, 2048) and device length decide where GPT backups and UDF anchors sit, and a raw image carries
neither ("grown after creation" is a common state). A FAT short name decodes by a reader-chosen OEM code page; Joliet-versus-Rock-Ridge
preference is a reader choice; case folding (NTFS `$UpCase`, exFAT upcase, HFS+ decomposition) is lookup behaviour, not a listing;
ISO, FAT and UDF timestamps are structured local time; ISO both-endian fields can disagree.

**Proposed change.** A `device` record, `reader_parameters`, lookup test vectors ("name X opens object Y, name Z does not"), structured
raw timestamps. **Decision (user, 7-8 December 2026):** as proposed (all four are Phase 1 fields).

## SI-080: No rule for format families and shared sub-catalogs

**Skill:** conventions section 2 (IDs per `<FS>`), corpus-prove-case, review rounds
**Source:** Fable skills review

**Expected.** Whether ext2/3/4, FAT12/16/32, or ISO plus its extensions are one catalog or several is undefined. Shared material
(compression codecs, partition tables inside containers) would be rediscovered per format. One VM boot per case on Windows or macOS
is unaffordable.

**Proposed change.** A family rule; shared sub-catalogs (codecs, partition tables) referenced across formats; proving batched per
format configuration on VM hosts. **Decision (user, 7-8 December 2026):** one catalog per family only when the members are really similar (FAT12/16/32 one catalog if so); ISO keeps its extensions in the ISO catalog unless an extension is large enough to be a format of its own. No shared sub-catalogs: payload is opaque (SI-075). Compression codecs stay with the format that uses them (orchestrator's inference, not stated by the user).

## SI-081: The coverage and ledger steps spend work a rule could save

**Skill:** corpus-discover (step 1 sources, coverage step), corpus-version-survey (step 5 brief)
**Run:** ext4 Phase 1 attempt 2, last stretch

**Observed.** Coverage found 1,820 uncovered files, 1,393 of them e2fsprogs `tests/`; triage kept 12 entries; 6 of 11 Sonnet reading
groups (2-4 h each) found no new case; about 11% of the last stretch's cost for about 17 cases. The four version-decide units each
chose their own `recorded_as` words and extra fields; a 3.4-hour assemble unit normalised them.

**Proposed change.** Skip rules (test data, build glue, translations) decided in step 1 when sources are fetched, written to
`sources-skipped.tsv` by script; the decide brief carries the exact ledger schema and vocabulary, checked by lint (SI-064). **Decision (user, 7-8 December 2026):** no rule-based skipping. Uncovered files are triaged cheaply, by a Haiku skim or a grep/script for structure and field names, and Sonnet reads only the flagged files. The decide brief carries the exact ledger schema and vocabulary, checked by lint.

## SI-082: Review, settle and fix loop on every new output, so the run has no end

**Skill:** conventions section 0 ("Review rounds"), corpus-pipeline, "Done means" in corpus-discover, corpus-invariants and
corpus-version-survey; relates to SI-056, SI-058
**Run:** ext4 Phase 1 attempt 2, 5-7 December 2026

**Observed.** Every output that changes records is reviewed, the review's disagreements are settled, the settle changes records and
sometimes adds new ones, and those go to review again. Nothing says when the chain stops.
- 696 worker units so far: 152 production, 403 review, 71 re-review, 31 settle, 9 redo, 30 fix/gate/apply.
- After the main areas were done, the last two days were almost all follow-on rounds: invariant re-reviews, settle-a..e, interactions
  review and settle, coverage review and settle, ledger review, settle, review of the settle's new cases, settle-2, final-cases review,
  and then since fixes in 8 slices.
- A settle often adds records (ledger settle: 8 new cases, 74 changed rows), and the reviewers of those records then disagree with the
  settle itself (ALLOC-990 and FILESIZE-990 to be retired; the migrated-case ruling undid part of it), which needs a further settle.
- New gates find new defect classes late: the since recheck, run on the full catalog once it was fast enough, reported about 410
  dating errors in 301 records already reviewed and settled, starting another fix and review round.
- The run ended because the user set a deadline, not because a stopping rule was met.

**Why it matters.** Cost and wall clock are open-ended, and each round adds new first-pass records that need their own round. A run
that cannot say "done" cannot be scheduled across dozens of formats.

**Proposed change.**
- A fixed pipeline per output with a fixed number of passes: produce, gates, one review, one settle, gates. Records a settle creates or
  rewrites get gates and a re-review of the changed claims only, once; what is still disputed after that is marked `incomplete` with
  the dispute, not sent round again.
- All mechanical gates (dates, labels, links, support, citations) run on every unit before review, not at the end, so late defect
  classes are found early (SI-059, SI-063 to SI-066).
- Stopping rule from the measured residual (SI-058): when the audit sample meets the bar, the step is done; otherwise fix by defect
  class and re-audit, at most once.
- A run budget in the plan (units or hours per step); reaching it ends the step with an honest report of what is left.

**Decision (user, 7-8 December 2026):** as proposed: fixed passes, one re-review of changed claims then `incomplete` to the user, gates before review, a budget per step. User: "we definitely need limits. Hopefully we can improve the skills so much that we don't hit them."

**Revised 2026-12-12 (user, after Fable's review):** corpus-invariants and corpus-version-survey move to the trace-first shape
(written after the traces, checked in the unit, `review: sample` per SI-100 item 3). The full produce/Haiku review/Sonnet settle
pipeline stays only for discover steps 2b, 3 and 5 to 8 (the completeness questions).

## SI-083: Phase 1 tries to prove every claim instead of discovering cases

**Skill:** DESIGN, corpus-pipeline (main skill), corpus-discover, corpus-invariants, corpus-version-survey, conventions, common tools;
supersedes parts of SI-043, SI-059, SI-063, SI-064, SI-065, SI-067
**Source:** user, after the SI decisions round, 8 December 2026

**Observed.** Attempt 2 cost 2.4x attempt 1, mostly on rigor: a verified quote for every claim, release dating for every claim, and
review, settle and fix rounds on whether a cited line says exactly X. Cases rose only about 20% (847 to 1,039), and the Fable reviews
found the remaining problems are mainly missing scenarios (ext4 15-25 cases, VHDX 40-50), not wrong ones. The tools decided in this
round (strict citations, support gate, derived dates, revision dating) would add more of the same. The user: the project's scope
ballooned because it was unclear whether Phase 1 describes the formats in their entirety, with machine-checkable claims, or
something softer and more prose-like.

**Why it matters.** Every Phase 2 result is backed by an observation on a running system (SI-073 decision). So a wrong Phase 1 claim
is cheap (Phase 2 builds, observes and corrects it) while a missing scenario is expensive (nothing downstream finds it).

**Decision (user, 8 December 2026):** "Let's refocus so we're more on the discovery side of the formats in phase 1, and recall that
phase 2 is the construction part." A main skill holds the phases as designed and states that Phase 2 is the building part.
- Phase 1 is discovery: recall of scenarios (what a reader can meet), with enough structure for Phase 2 to build each one.
- Structured where a script or Phase 2 consumes it (ID, area, one-line scenario, build recipe: writer and options or field edit with
  offsets, requires/excludes, device, files with roles, expected reader result in the fixed vocabulary, confidence); prose elsewhere
  (rationale, history, notes). Citations are pointers (file and line or section), not verified quotes.
- Rigor in proportion to whether Phase 2 can catch the error: byte layouts used for field edits stay exact; reader and checker
  behaviour can be soft (Phase 2 observes it); `since` is coarse ("needs an old writer" and which), not an exact release per claim.
- Review asks "what scenario is missing, and can this be built", not "is this claim exactly supported".
- Effect on this round's decisions: SI-043, SI-059 (derived fields beyond a coarse writer era), SI-063, SI-064 (beyond a light schema
  lint and the link/duplicate checks), SI-065 and SI-067 (revision dating) are superseded and not applied. SI-067's spec anchor
  extraction stays as a recall aid. Recall, scope, limits, driver and record-shape decisions stand.

## SI-084: Tool options are treated as a source of cases instead of build recipes

**Skill:** conventions (anchor lists, "Where a form goes"), corpus-discover (anchor lists, mapping, coverage), `unmapped-anchors.py`
**Run:** ext4 Phase 1 attempt 2; user, 8 December 2026

**Observed.** ext4's anchor lists hold 612 tool-option rows (mke2fs 179; tune2fs 124, debugfs 99, e2fsck.conf 58, e2fsck 43,
environment variables 32, fuse2fs 25, resize2fs 17 and others), 233 mount options and 157 ioctls, and the rule was that every anchor
row maps to a case or is dispositioned. All 2,479 anchor-map rows were mapped; the tool-option rows alone point at about 586
distinct cases, and 157 cases exist only because of a tool, mount or ioctl row (debugfs 89, tune2fs 50). `item|group|value` keys on
option lists produced the 1,273 then 2,150 near-duplicate pairs (SI-045), and Fable counted 70-90 writer-policy cases. The user:
"Surely there aren't 600 named fields in ext4 we need to test because some tool is capable of setting it. We test the fields because
we know that specific values hold specific meanings - we don't need to test exhaustively if we can parse e.g. each value in an enum."

**Decision (user, 8 December 2026):** cases come from on-disk meaning, not from what a tool can set.
- Case sources are the structures, fields, flags and enum values a reader parses. Tool options, configuration keys, environment
  variables, mount options and ioctls are build recipes and recall hints: they fill a case's build recipe ("produced by mke2fs -O
  metadata_csum") and may point at a meaning not yet listed, but they do not need a case each and are not counted in coverage.
- A field gets one case per value class that changes how a reader interprets the structure (layout, size, which other fields are
  valid, which algorithm applies). Values that are plain data (counts, timestamps, UUIDs, labels) are parsed by the same code: one
  representative case, plus the reader-driven edges (minimum, maximum, unknown or reserved value) from SI-062.
- An enum gets one case per value only where the reader must branch on the value; otherwise a representative value and an invariant
  for unknown values.
- Options with no on-disk effect (runtime mount options, checker configuration, environment variables that only change tool
  behaviour) are out of scope; options that only reach a meaning another option already reaches add a second recipe to the existing
  case, not a case.

## SI-085: No completeness criterion for the case set

**Skill:** corpus-pipeline (main skill), conventions, corpus-discover (reader-driven step, "Done means"), review packets
**Source:** user, 8 December 2026

**Observed.** Phase 1's "Done means" checks that listed anchors are mapped and records are well formed. Nothing states what the case
set as a whole must achieve, so completeness was judged by coverage of sources (every file read, every anchor mapped), which rewarded
tool-option cases (SI-084) and still missed reader scenarios (SI-062).

**Decision (user, 8 December 2026):** "Cases should be designed so that when we cover all of them, we can reasonably say that we
won't encounter an image out there which has e.g. a longer length file name we've never encountered before, or some weird casing, or
some directory tree format we've never seen before and so on."
- The goal of the case set is that every image met in the wild falls into a class some case covers. Completeness is judged against
  the variation a reader can meet, not against the sources read.
- For each structure, list its dimensions of variation and partition each into classes, each with a case: lengths and counts
  (0, 1, typical, the format's maximum, and where a value spills into another block or a different representation); character
  set, encoding, casing and normalisation; alternative representations of the same data (e.g. linear, hashed and inline
  directories; direct, indirect and extent mapping); nesting and depth; ordering; holes, sparse and unwritten regions; versions and
  feature combinations that change the layout; redundant copies and damaged or interrupted states.
- Review asks: "could a real image fall outside every class listed here?" A yes is a missing case.
- The limit (user, same day): "We don't need to scan the Internet for a disk image with just that byte more .. it is allowed to say
  that we don't support some undocumented format because it's indistinguishable from corruption." Classes come from what the
  sources (specification, reference reader and writers, known writers) define or produce. A variant no source documents and no known
  writer produces is not hunted for; a reader may treat it as corruption, and the catalog records that stance as an invariant (the
  reader rejects or ignores it) rather than as a case. No searching for sample images in the wild.


## SI-086: Placement is ambiguous when reader and checker disagree

**Skill:** conventions section 3, rules-template section 3
**Source:** ext4 amendment, six open questions answered by the user, 8 December 2026

**Observed.** The "Where a form goes" table has one row for "reader or checker refuses" and one for "reader reads as valid". When the
kernel mounts a form e2fsck aborts on, both rows apply. The ext4 run asked six questions of this kind.

**Decision (user, 8 December 2026):** checker refusal of a form no writer produces makes an invariant ("We should probably consider
it an invariant so we can proceed"); a form that can only fail below the format is an invariant by transitivity; a form reader and
checker both tolerate is a case and the reader tolerates it ("we should do what the kernel does"); a host API limit is not a refusal
("We definitely follow the kernel here"). Stay strict: this places existing forms, it does not open new ones. Written into
conventions section 3 and both rules.md files (version 2).

## SI-087: Duplicates across areas are never decided

**Skill:** corpus-discover and corpus-invariants ("Done means"), find-dups.py
**Source:** observer check of both amendment runs, 8 December 2026

**Observed.** "Done means" runs `find-dups.py --done` per area. With `--all-areas`, ext4 has 80 case and 11 invariant pairs, VHDX 65
and 43, undecided on both signals. Fable's ext4 duplicates were mostly cross-area.

**Proposal.** Done requires every `--all-areas` pair on both signals decided; text-only cross-area pairs stay a hint.

## SI-088: variation.py checks work rows, not the catalog

**Skill:** tools/corpus/common/variation.py
**Source:** observer check of the VHDX run, 8 December 2026

**Observed.** `variation.py --done` globs every folder under `.corpus-work/<fs>/variation/`, including `<object>.settle` and
`<object>.review-1`, and fails on stale rows; the installed `catalog/<fs>/variation.tsv` is only checked by lint.

**Proposal.** Read only `<object>/` folders, or check `catalog/<fs>/variation.tsv` with `--done`.

## SI-089: Orchestrator mechanics

**Skill:** corpus-pipeline, driver.py, brief-template
**Source:** both amendment orchestrators, 8 December 2026

**Observed.** The driver has no command to reset a unit or add gates, so `state.json` was edited by hand; `merge.py` exits 1 on lint
warnings but still writes; ext4 settled most disputes in extra fix rounds instead of handing them to the user; a subagent
orchestrator may not write `report.md` (the harness refuses .md reports from subagents); workers read other units' logs and left a
repo-level `tmp/`.

**Proposal.** Add `driver.py reset` and `add-gate`; make `merge.py` all-or-nothing; the orchestrator returns the report text and
the parent writes it; briefs forbid other units' folders.
## SI-090: No objective measure of Phase 1 completeness

**Skill:** corpus-pipeline (Phase 2, as an idea only)
**Source:** user, 8 December 2026

**Observed.** Completeness of the case set is judged by reviewers ("could a real image fall outside these classes?") and by two
enumeration passes that disagreed widely. Nothing measures it.

**Idea.** Where the reference reader or checker is open source (ext4: e2fsck, debugfs with gcov; the kernel driver with gcov or KCOV
in a VM), run the built images through instrumented code and triage every uncovered branch in the on-disk parsing code: missing
case, invariant (corruption path, no image), write or runtime only, dead code. Stop when every such branch is triaged, not covered.
Coverage is a referee, not the generator: it cannot see value boundaries that run the same lines, expected results, forms the
reference reader never meets, or closed-source formats.

**Decision (user, 8 December 2026):** "Make it an undefined bit of phase 2. More of an idea we might need to act on. We'll always have
to do what we can since the absolute best would be a spec like VHDX which was correct." Noted in corpus-pipeline as an idea, not a step.

**Revised 2026-12-12 (user, after Fable's review):** coverage defined for the open checker only: e2fsck built with gcov, run over the
pilot's images, uncovered branches that read on-disk bytes triaged (`tools/corpus/common/coverage.py` and `triage-uncovered.py`).
Kernel coverage stays an idea. Action to run after the pilot.

## SI-091: Anchor lists give field layouts but not how to find each structure

**Skill:** corpus-discover (anchors, `anchors/on-disk/`)
**Source:** user, 8 December 2026 (side question: hex-editor templates)

**Observed.** The on-disk anchor lists hold every structure's fields (offset, size, type), enums and flags: enough to overlay one
structure on bytes. They do not record how to reach each structure from the start of the volume, so a reader of the catalog cannot
follow every reference without going back to the sources. Missing, for ext4: locators (superblock at 1024, descriptor table after it,
descriptor size by 64bit, meta_bg and flex_bg placement, backups under sparse_super, inode position from the group and inode size);
layout selectors (i_block as extents, block map, inline data or fast symlink; osd2 by creator OS; in-inode xattrs after
i_extra_isize; journal tag size by csum v2/v3 and 64bit); chains of variable-length records (rec_len, extent depth, htree levels,
journal block sequence). VHDX needs little: the spec gives every offset.

**Idea.** Phase 1 could keep, per structure, a pointer to where its locator and layout selector are defined (a source line or spec
section), one row per structure, not per case. Hex-editor templates themselves are out of scope.

**Decision (user, 8 December 2026):** "It's out of scope. It's just a thing we could consider for phase 1 - identifying enough info
(where to find it) to do such a task." Recorded as an idea; not applied.

**Revised 2026-12-12 (user, after Fable's review):** adopted in minimal form: `catalog/<fs>/locators.tsv`, one row per structure
(columns `structure size locator kind pointer`): the expression over named fields that finds it and its reference kind. A field
edit's `structure` starts with a locator row's name; the lint checks it when the file exists (record-format version 2, section 5).

## SI-092: Tools cannot record an invariant moved to a case or clear an open entry

**Skill:** conventions (`retired_reason`), lint-catalog.py, set-open.py, VHDX spec-layout anchors
**Source:** VHDX reserved-groups change, 8 December 2026

**Observed.** Rules v2 moves invariants to cases, but `retired_reason` allows only wrong, duplicate, out-of-scope and
moved-to-invariant, so both rounds used `duplicate` with a note. `set-open.py` can add an open entry but not clear one, so each run
wrote its own script. VHDX `spec-layout.tsv` gives the metadata table entry's Reserved2 at 24:4 (it counts the bit-field word
alone); the true offset is 28, as `structure-extra.tsv` has it.

**Proposal.** Add `moved-to-case` to the vocabulary and lint; add `set-open.py --clear <record> <question>`; fix the VHDX anchor
script for bit-field words and rerun it.
**Applied in part (9 December 2026):** `moved-to-case` is in the vocabulary and the lint (ported from ext4-attempt-2). The VHDX anchor fix is still open; `set-open.py
--clear` is in (SI-095).

**Still open (2026-12-12, Fable's review):** the VHDX spec-layout list puts Metadata Table Entry Reserved2 at offset 24 (truly 28), and the VHDX `rules.md` still names `writers.tsv` and `anchors/...` (fix in the VHDX fix pass).

## SI-093: Phase 1 leaves no entrypoint, no "done" line, and a report that reads as a log

**Skill:** conventions sections 1, 2 and 7; corpus-discover, corpus-invariants, corpus-version-survey and corpus-pipeline "Report"
**Source:** review of the finished ext4 and VHDX catalogs, 9 December 2026

**Observed.** A catalog folder has no entrypoint: its feature prefixes (35 in ext4) are explained nowhere. Nothing records that
Phase 1 is done, though ID permanence hangs on it. `report.md` grew by prepending rounds and amendments, so the current counts must be
dug out. Pending work lived only in git-ignored `.corpus-work/` and was lost when the worktree was removed. Conventions listed Phase 2
files among the catalog files.

**Decisions (user, 9 December 2026):** a README with "a line per feature", not a line per file ("that's maintenance"). Phase 1 is
"potentially never done, although it may be done for years at a time": track which source versions it is done for. "We definitely
need phase 1's product to be a workable output, not a ledger of things to read through." Containers: "we should avoid at all costs
cross-catalog stuff ... VHDX is just a container."

**Applied.** `catalog/<fs>/README.md`: format, "Current as of" (source versions from `sources.json`; written only when the checks
pass; IDs are permanent from the first one), one line per feature prefix and invariant area. `report.md` is the current state,
rewritten each run, with known gaps detailed enough to resume without `.corpus-work/`. Phase 2 files are listed apart. Section 7:
no record depends on a payload's contents or names another catalog's IDs. Existing catalogs get a README at their next run.
**Follow-up (user, 9 December 2026): "Fold report into readme then. Ensure the skills keep it updated."** `report.md` is gone:
`README.md` is the catalog's one living document, with sections Format, Current as of, State, Known gaps, For the next phase,
Features (the feature registry) and See also; sections 1 to 5 stay under about 150 lines. Each skill that changes the catalog
(discover, invariants, version survey, prove-case, plan, build, describe) updates the sections it owns before it finishes.

**Note (2026-12-12, Fable's review):** a catalog README never sends the reader to `.corpus-work/`; what a resumer needs (open-question groups, decisions) goes in the README or `rules.md` (the catalog fix passes move it).

## SI-094: The catalog commits work files and nests folders it does not need

**Skill:** conventions sections 1 and 3; corpus-discover, corpus-invariants, corpus-version-survey, corpus-pipeline; templates; the
common tools
**Source:** review of the Phase 1 layout, 9 December 2026

**Observed.** `catalog/<fs>/` had 18 entries, three of them folders of extracted lists that scripts regenerate from the pinned
sources; two maps with the same columns; `writers.tsv` repeating the writers of `sources.json`; `checkpoints.json` holding the
version cut-off apart from the sources; `ledger-candidates.jsonl`, the version survey's working input.

**Decision (user, 9 December 2026):** "Definitely reduce what we don't need to keep around. We can also reduce some of the nesting of
folders ... We should use git for history, if we f.ex. want to compare a generated file over time.. but not if we're just using it
for work, and always generate/handle it from scratch."

**Applied.** `catalog/<fs>/` is flat with 11 files: README, rules, sources (now with `writers` and `survey`), cases, invariants,
writer recipes, ledger, variation, `map.tsv` (both maps), duplicate decisions, skipped sources. Extracted lists go to
`.corpus-work/<fs>/lists/{on-disk,recipe,invariant}/` and ledger candidates to `.corpus-work/<fs>/`, regenerated each run.
Conventions section 1 states the rule for what is committed. Existing catalogs are converted at their next run.

**Revised 2026-12-12 (user, after Fable's review):** the recipe key lists are committed as `catalog/<fs>/keys.tsv` (the option keys
records spell in `requires`, `excludes`, `variants` and routes), and the lint checks keys against it when present; other lists stay
regenerated work files.

## SI-095: The corpus tools scale badly and the driver can lose a write

**Skill:** conventions section 0 ("Review rounds") and section 3 ("Writers"); corpus-discover, corpus-invariants and
corpus-version-survey (step tables, "Done means"); `union.py`, `find-dups.py`, `driver.py`, `merge.py`, `packets.py`, `gitrel.py`,
`coverage.py`, `variation.py`, `set-open.py`, `lint-catalog.py`
**Source:** review of the corpus tools, 10 December 2026

**Observed.** `union.py` scored every pass-1 stub against every pass-2 stub with a full difflib ratio before the anchor test (14.4 s
for 500 x 500 stubs). `find-dups.py` scored all pairs and dropped same-area pairs only afterwards (about 8 s for 2,000 records), with
no way to check one unit against the catalog. `driver.py next` ran gates while holding `driver.lock`, which another call deleted as
stale after 120 s: a long gate let a second caller in and a state write could be lost. Every call rewrote `state.json`, `status`
included, and `next` rescanned all units per candidate for the budget. `merge.py` asked `merge-ready` without a step, so only open
xref units blocked a merge. A Haiku unit per review batch only ran `packets.py`, which re-read a source file per pointer, keyed
excerpts by whole file text and rescanned `variation.tsv` per record. `coverage.py` scanned every skipped row per file;
`prev_release` re-sorted all tags per call. A `writers` entry could not say how a writer reaches the format; a committed
`variation.tsv` could not be checked without the row files; an `open` entry could not be removed by script; nothing checked the
README's sections or feature registry.

**Applied.**
- `union.py`: pass-2 stubs indexed by anchor key, only pairs sharing a key scored; anchorless stubs compared only with anchorless
  ones; real_quick_ratio and quick_ratio before ratio, one SequenceMatcher per pass-2 stub. Same matches; 14.4 s to 0.22 s.
- `find-dups.py`: same-area pairs skipped before scoring; candidates from an inverted index (prefix filtering at half the smaller
  word set, which is lossless for the 0.7 word test; plus pairs sharing a rare word up to a one-letter edit, and records with no rare
  word against all). The text-ratio part is not provably lossless, so `--exhaustive` keeps the old all-pairs scoring. Same output
  on the tests and on synthetic 2,000-record catalogs; about 8 s to 1 s. `--new FILE` compares only a unit's records with the
  catalog and each other (0.2 s), for a per-unit gate.
- `driver.py`: gates are marked running and saved, the lock is released while their commands run, and the result is recorded only
  if the gate is still that run; a gate whose runner died is taken by `retry-gate`. `driver.lock` holds the holder's pid and is stale
  only when that process is gone or after an hour. `state.json` is written only when it changed, never by `status` or
  `merge-ready`; budget counts are computed once per `next`.
- `driver.py` builds the review packets when it queues the reviews: the output is split into the step's `review_batches`, and each
  review folder gets `batch.jsonl` and `packet-<n>.md`, handed out as `batch_records` and `packets` (or `packets_error`). No packets
  unit any more; `packets.py` stays for manual use, with source text cached per (source, tag, path), lists and `variation.tsv` read
  once and indexed by record ID (300 records: 1.57 s to 0.19 s, same packets).
- `merge.py` passes the step of the merged units to `merge-ready --step` (or `--step`), so an open unit of the step refuses it.
- `coverage.py` looks skipped rows up by exact path and by each parent directory; `gitrel.py` sorts release tags once per tree.
  Unused in the tools: `Git.pickaxe`, `first_releases`, `log_info`, `added_files`, `commits_touching` (kept).
- `writers` entries may carry `via` and `paths` (lint, conventions section 3). `variation.py --check` checks the committed table as
  it is. `set-open.py --clear ID QUESTION` removes one open entry (SI-092). `lint-catalog.py README.md` checks the sections of
  conventions section 1 and that Features names exactly the case feature prefixes and invariant areas in use; it is in the done
  checks.

## SI-096: Nothing measures whether the catalog is true, and nobody can read it all

**Skill:** new `corpus-audit` (with `auditor-brief.md`, `judge-brief.md`, `sample-brief.md`); corpus-pipeline (phase table, state
table, next step 2a); corpus-discover ("Done means"); conventions section 0 (models); glossary ("Auditing");
`audit-seed.py`, `audit-check.py`, `audit-sample.py`
**Source:** ext4 round F and its sampled audit, and the user, 10 December 2026

**Observed.** Every Phase 1 check is structural: lint, pointers resolve, anchors mapped, variation closed, no undecided duplicates.
None says whether a record is true or whether a form is missing, and the user cannot verify a catalog of a thousand records by
reading it, nor find outside experts who could. Round F ran lean (one Opus coordinator, Sonnet subagents, no review pipeline) and
passed every check; an independent sampled audit of 176 of its 1,421 changes then found 23 errors, 2 major: about 5.3% weighted
(95% interval 3.5 to 7.2%), major about 0.6%. Prose cleanup was clean (0 of 78); build, status and field-edit changes were wrong in
12 of 35. A brief that only says "use the skills" is not enough: two delegated workers had the skills loaded and never invoked them.

**Applied.** Phase 1 ends with an adversarial audit. Waves of Sonnet auditors, each with its own starting point (source slices or
random records, a lens, a reading order, a name and optional unrelated noise text; about 20% twins), report only what is wrong or
missing, with verbatim quotes. `audit-check.py` drops findings whose quotes are not at the cited lines and groups the rest; Opus
judges rule (the one Opus worker, conventions section 0), with a blind second judge on 10%. Confirmed findings become fix units or
new records. Waves stop when every slice has been attacked and two waves of at least 10 auditors confirm no major finding; the
README's State carries the numbers. A round that changed more than about 50 records gets a sampled audit (`audit-sample.py`): a
weighted error rate with an interval, and a full review of any kind of change above about 10%.

**Open.** Whether noise text adds diversity beyond material, lens and order is untested; the skill says how to measure it (twins'
overlap and confirmed findings per auditor, one wave each way). The stopping rule's numbers are first guesses for the pilot.

**Revised 2026-12-12 (user, after Fable's review):** the wave limit is set at pre-flight, default three whole-catalog waves plus one
targeted wave on what each fix round touched; then stop, write "accepted at the wave limit" with the last wave's yield, and hand
over to Phase 2. The auditor noise passage is dropped; lens and order variation stay; twins only in the first wave.

## SI-097: Builds are written from what an option is for, not from what the tool's code does

**Skill:** corpus-discover (new step 4b "Trace the builds", workers table); conventions section 2 layout (`traces/<tool>.md`);
rules-template section 4; corpus-audit (error-type table, targeted wave, auditor brief); `audit-seed.py` (`--records-match`,
`--sources-match`)
**Source:** audit waves 1 and 2 on ext4 and VHDX, 10 December 2026; decision (user, 10 December 2026)

**Observed.** Of the confirmed major findings, `unbuildable` was 4 of 7 (ext4 wave 1), 14 of 28 (ext4 wave 2), 2 of 2 (VHDX wave
1) and 5 of 13 (VHDX wave 2), with layout errors from wrong base images on top (VHDX wave 2: 5 builds assume a 4 MB qemu-img base,
qemu makes 8 MiB). Every one names a tool and option that exist and nominally do the thing, but the code has a guard the build left
out (a journal, a v2 policy, metadata_csum, a mode's parameter set, a quota format), or a field edit breaks a second layout rule.
Step 2b only lists writers; elaboration writes `build` from man pages and option tables; the review asks whether the build can be
made "from what it says"; no step reads the tool's code. A wave of 10 auditors keeps finding 13 to 28 majors, so waves alone will
not converge.

**Applied.** Step 4b: trace units read each tool's code per option, from entry to write (guards, defaults, writes, parameter
rules, resulting layout) into `catalog/<fs>/traces/<tool>.md`, with the layout of every field-edit base; check units then test every
case's `build` against the traces (writer route: guards hold; field edit: the layout after the edits against every layout rule) and
the `expected` result against the branch the built image takes. Order of the run: a pilot on the areas with the most findings, a
targeted audit wave on those areas at once (to find any new class of error to include), then the whole catalog, then audit waves.
Alternative considered: leave builds to Phase 2, where building the image proves them; rejected by the user, who wants Phase 1 as
close to done as possible.

**Pilot, VHDX (a14c6a7, 10 December 2026).** Four areas: 117 cases (94 fixed) and 67 invariants (26 fixed); the main error was
literal field-edit offsets on a Windows base whose layout no document gives. Blind measure: 10 of the 13 confirmed wave-2 findings
in the areas caught; missed a prose sub-step, a reader claim and an open bound. The targeted wave after it confirmed 4 majors
(11 before) and showed one class 4b did not address: **reader behaviour** (7 of 12 confirmed), mostly qemu's, where the reference
reader is closed. Step 4b was changed: reader traces (open readers branch by branch; a closed reference reader from the
specification's reader rules); check units cover every step of a route, every number in prose and every open bound, include the
bases from other areas, run bases first, derive `expected` from the reader traces; "a fresh image" must name its writer; a closed
writer's unobserved base layout means rebase or offsets as expressions; re-reviews on Sonnet with before and after side by side.

**Pilot, ext4 (1e3da7f, 10 December 2026).** Quotas and extents: 121 records, 77 fixed. Blind measure: 8 of 10 confirmed wave-2
findings caught (every build one); missed a prose edit target and a rule text. The targeted wave confirmed 16 majors, of which 5
were written by the check units themselves (route arithmetic, "no writer" inferred from a trace gap, a trace not applied) and passed
a Haiku re-review; 4 were reader paths no trace covered (a compile-time check, a helper outside the source paths). Step 4b was
changed again: worked numbers for every added route and their recomputation in review; a trace gap is `unobserved`, never "no
writer"; exact edit targets, no ranges; writes followed to the on-disk value; reader traces with compile-time switches and the
checker; `older:` builds traced at their tag; any trace surprise goes to stub leads; check units queued with only their records.
Open for the user: `requires` is record-wide, while routes that reach a feature later (tune2fs) need it off at creation (11 of the
pilot's 25 disputes).
**Open.** Whether traces should be structured: the VHDX pilot suggests a JSONL of parameter sets and mandatory options per tool, so a
script can catch a missing mandatory option in a sub-step; layouts and guards stay prose.

**Revised 2026-12-12 (user, after Fable's review):** traces stay first (SI-100); after the first audit wave, a Phase 2 pilot on one
area per format (default routes only), and what fails comes back as fix units. Action to run: the pilot.

### SI-098: a fix reaches the record judged, not its siblings
**Found by** VHDX audit waves 4 and 5 (11 December 2026). After the whole-catalog step 4b round, majors fell 13, 4, 4, 2 over waves
2 to 5. Of wave 4's four majors, two were the same fault left in a sibling of a record already fixed (VHDX-DIFF-025 kept the relative
`-ParentPath` that VHDX-DIFF-044 lost in the trace round). Fix units are told to search for siblings and did (22 fixed), but a scan
of the text the fixes removed still found one more (VHDX-INV-BAT-063 describing its base with the old relative path).
**Change.** `tools/corpus/common/sibling-scan.py catalog/<fs> --since <rev>` word-diffs every changed record against REV and lists
live records that still carry a removed span (only spans with an option, path, number or field name: plain prose is skipped). Run
after each merged fix wave (corpus-audit step 6) and each merged wave of check units (step 4b); one unit checks the hits. fix-brief
writes `changed-ids.txt`, no longer `fix-list.txt`, which is the driver's scope file.
**Wave 5's remaining classes** (not changed yet): a lead folded into another record's notes instead of a record (step 4
granularity); an `also_breaks` missing a second rule that the edited offset breaks (a script could pair edited offsets with the
structures other invariants protect); BAT counts in prose (4b prose numbers). The step 7 record of the VHDX worker could not be
written here (headless permissions); this entry carries it.

### SI-099: does the process beat blind scenarios? (open)
User, 11 December 2026: deferred until Phase 1 is done. Have a model with no catalog write about 50 ext4 and 50 VHDX DiscUtils
scenarios. Judges sort each one: covered by the catalog, a catalog gap, unbuildable, or wrong expected result. In Phase 2, count
which DiscUtils bugs came from records a blind list would also have had.

**Revised 2026-12-12 (user, after Fable's review):** run the blind-scenario baseline now on both catalogs (50 scenarios per format,
one judge sorts covered, missing or out of scope). Action to run.

### SI-100: speed up the pipeline for the next filesystem (applied, see the closing note below)
User, 11 December 2026: evaluate before starting a third format. Candidates:
- Trace the builds (step 4b) before elaboration, not as a whole-catalog fix round afterwards (304 of 366 VHDX records needed fixes).
- Fewer orchestration layers.
- Close the driver gaps the workers bypassed: `init --force` to add steps, unit budgets, the merge queue.
- Workers ending their turn early at a usage limit.
- How many audit waves are really needed.

**Closed** (12 December 2026) by the token analysis of 2,684 transcripts (`.corpus-work/token-analysis/token-analysis.md`). Cost is
context size times turns: 13,562 M cache-read tokens against 94 M output; an average subagent builds about 190k tokens of context over
37 turns. Spend went 20.0% to coordination (23 orchestrator sessions, about 247 turns each), 16.7% to the pre-trace review and settle
rounds, and 15.4% to the step 4b trace round, which fixed 1,131 of the 1,348 ext4 records those rounds had passed (84%). Changes:
1. **Trace first.** corpus-discover's traces are now step 3b, before elaboration; step 4 writes each record against the trace
   sections of its route and reader and does the old 4b check while writing. Steps 4 and 4b have no review batch and no settle.
   Step 4b is now only the rerun path for records written before their traces existed.
2. **Context diet.** `packets.py` builds a unit packet (`--rules-sections`, `--traces`, `--trace-match`): the unit's records,
   the trace sections they name or that cover the area, the rules sections it needs, and the source excerpts, in `context.md` and
   `packet-<n>.md`; the driver builds it from `run-plan.json` `packet`. The brief template says to read the packet, read sources
   by line range, cap searches, and never read whole trace, rules, conventions or skill files.
3. **Sampled re-review.** `review: sample` steps: `driver.py sample` re-reviews one in four of a wave's units (at least one per
   area); `done --errors-file` escalates a sample with errors to the whole unit, and a whole unit with errors to a `rework` fix
   unit (conventions section 0, "Review rounds").
4. **Cheaper coordination.** `wave.py` merges a wave, runs the sibling scan, commits, samples, and appends one line to
   `PROGRESS.md` (was `STATE.md`); `driver.py status --short` gives one line per step. The orchestrator reads status lines and
   one-line replies only, and starts a fresh session per wave. Reusable steps are scripts that print one line (user, 12 December).
5. **Right-size models.** Haiku for mechanical units, Sonnet for writing and checking, Opus for orchestration decisions and judges
   (conventions section 0, "Models").
Scripts: c45c9f4 (packets, driver, wave.py) and 62ed0cf (quiet default output for every script). Not measured yet: the next format's Phase 1 cost against ext4's; the audit's major findings per
wave remain the measure of quality.

**Revised 2026-12-12 (user, after Fable's review):** item 3 revised: the first wave of steps 4 and 4b in each format is re-reviewed
whole (`review: all`); sampling (`review: sample`) only when the measured correction rate is below about 10%, else fix the brief or
traces first. Item 5 revised (with SI-036): Opus sessions for decisions (pre-flight, rules file, questions, report); the queue loop
(`next`, dispatch, `done`, `wave.py`) runs on Sonnet, one session per wave; a failed gate, failed unit or question stops the loop
for an Opus session.

### SI-101: one record format, and the user's rulings on the 18 ext4 record questions (applied; catalog fix pass pending)
**Found by** the ext4 trace round (`open-user-summary.md`: 18 groups, 99 `open` entries on 96 records) and Fable's review of the
draft rulings (12 December 2026). The record format lived in conventions section 3, the glossary and the rules template, and each
catalog's `rules.md` copied template sections 2 to 10. "Past form" had three definitions (A4 exists because they disagreed),
`excludes` was defined nowhere, no value of `expected` had a test (A1, A2, A3, A5), and 15 of the 18 rulings would each have landed
in two or three files.
**Decision** (user, 12 December 2026: "Apply proposed and fables edits", `.corpus-work/rulings/decisions.md`). Every proposal of
`rulings-draft.md`, with Fable's recommendation for A1, A5 and B4, Fable's wording and counts elsewhere, and Fable's section 4
items 1 and 3 to 7 as rulings. In short: a checker word is the verdict of one repair run plus the logical-manifest diff (a clean
replay is `no-change`); placement counts any non-clean verdict as refusing; `not-detected` only in invariants; a form is past only
when no writer produces it at its latest release; `checksum` always `recompute`, `leave-stale` or `none`; every route reaches the
form in `scenario`; allocator-placed structures are reached by a closed list of reference kinds; settings, actions and host
conditions are told apart; `excludes` defined, `*` for "absent", no varied setting pinned in `requires`, `variants`
machine-readable; effective lists inherit from the field-edit base; `break` may be a list whose elements name what they exercise;
crash states are cases with a field-edit default route; rules describe valid images; one state, one record; Phase 2 builds the
default route, each further writer route once and every break element; the pre-flight answers a checklist of known questions.
quotacheck as an ext4 `foreign-creator` (C2) is an ext4 ruling for its `rules.md`.
**Change.**
- New `_shared/record-format.md`, version 1 with a change log: the case and invariant records, build routes and breaks, field-edit
  references and checksums, `requires` / `excludes` / `variants`, the expected words each with its observable test, placement,
  writers, what Phase 2 builds and observes, the variation table, the pre-flight checklist, and what a `rules.md` fills in.
- Conventions section 3 is a pointer plus the process that stays (who writes which field, the writers list, gaps go to the user);
  the reviewer and settler instructions moved into section 0, "Review rounds". The glossary keeps words and points to the record
  format. The rules template keeps only the format-specific sections (run facts and record-format version, scope, writers, checker
  and verdict mapping, key mapping and build host, reference kinds, objects and granularity, format rulings).
- corpus-prove-case observes one repair run (no longer the no-change run, which does not replay a log) and the manifest before and
  after it, and builds further routes and break elements. corpus-discover's pre-flight goes through the checklist; its run-plan
  packets name record-format sections as `rf<n>`. Every skill and brief that cited conventions section 3 cites the record format.
- `lint-catalog.py` (7f23ebc) checks version 1 on live records and lints `rules.md` for the record-format version; `packets.py`
  takes `rf<n>` sections. Run on both catalogs (`.corpus-work/skills-edit2/lint-after.txt`): ext4 883 new problems (487 prose
  `variants`, 331 `checksum`, 28 past forms, 23 words by file, 13 base cases in `requires`, `rules.md` behind), VHDX 239 (159
  `checksum`, 44 `variants`, 33 base cases in `requires`, 2 words by file, `rules.md` behind).
**Open.** The catalog fix pass: both `rules.md` files name version 1 and drop the general text; the lint's list is its to-do list,
plus what no lint sees (A1 and A2 checker words, B1 route splits, B2 references, C1 route order, C4 and C5 rewording and retiring).
`varied-pinned` can report only once `variants` name option keys: rerun the lint after that conversion. Fable reviews
`record-format.md` once it is in place.

### SI-102: ext4's Phase 2 environment: WSL with LKL and custom ext4 builds (superseded by SI-105: a QEMU/KVM VM in WSL, LKL dropped)
**Found by** the ext4 v2 migration: `sources.json` `environment` was empty, and record-format C1 (crash and timing states are cases
with a field-edit default route, the crash route as evidence) and C6 (a route that needs a specially built tool states it in `how`)
assume a way to reach such states for real.
**Direction** (user, 12 December 2026): WSL, with the Linux kernel run in user space through LKL (Linux Kernel Library), and custom
ext4 builds along the way. Edge cases that need a crash, a timing window or a write cut short are produced either by attaching a
debugger and breaking at the cut point a writer trace names, or by a build patched to abort there. The practicalities (LKL version
and pinning, how e2fsprogs and the LKL tools see an image, the debugger setup, which variants to build) are settled when Phase 2
starts, together with the build pilot (SI-097 as revised) and the e2fsck coverage build (SI-090 as revised).
**Status.** Open. ext4 `rules.md` section 4 records the direction; `sources.json` `environment` is filled in when the host exists.
**Superseded** (user, 12 December 2026, SI-105): the environment is a QEMU/KVM VM inside WSL booting a pinned mainline kernel
(v7.3 for ext4; `tools/corpus/linux-vm/`). LKL is dropped. The debugger route stays, as `vm-run.sh --gdb`; a patched kernel build
stays possible.

### SI-103: One Build phase that ends in fixtures (applied)
**Found by** the user, planning Phase 2 for ext4 after the v2 migration: Phase 2 (construct, observe, plan) and Phase 3 (build
images) split one loop in two, Phase 4 (describe) rebuilt by hand what the build already knew, the product had no defined files or
names, and retired IDs stayed reserved for ever.
**Decision** (user, 12 December 2026, `.corpus-work/rulings/decisions-3.md`, final):
- Phases 2 and 3 merge into one phase, Build, which ends with a set of fixtures covering every case after a loop of fix and rebuild;
  Describe is folded in (the view, the dump and the manifest's claims replace the manifests and the evidence report). Phases are
  now 1 Discover, 2 Build, 3 Consume.
- IDs (A1, A2): `renumber.py` deletes retired records and numbers each prefix 001 to N at the end of Phase 1; no id-map is
  committed; IDs are fixed from the start of Phase 2.
- Terms: image, fixture, case. Build loop B1 to B4: prepare, a portable logger, observe and compare by script, greedy packing with
  state and core-structure cases on their own. Product C1 to C7: `images/<format>/`, slugs, image names, `.sha256`, view, dump,
  manifest with claims, build record, readme, a template, a schema and a lint.
- View keys (user, same day): common keys unprefixed, format-specific keys scoped as `<scope>:<name>` and registered in `rules.md`
  section 8; names, never coded numbers, for named values.
**Applied.** corpus-plan, corpus-prove-case and corpus-describe are retired (folders deleted; `.corpus-work/skills-edit5/deleted.txt`),
their content merged into corpus-build. This supersedes, in part: SI-070, SI-074, SI-075, SI-076, SI-079 (status notes in the table).
**Open, for the ext4 prototype:** the view schema (first version in fixture.md section 4), the per-format observe and prepare
scripts, how a Phase 1 rerun compacts IDs once fixtures reference them.

### SI-104: half the cost of an ext4 rerun
Problem (cost analysis, `.corpus-work/cost-analysis/report.md`, 2026-12-12): Phase 1 cost 7,503 units across the two catalogs.
Every corpus subagent ran as `general-purpose`, with 35k to 49k tokens of tools and instructions in every turn. Units ran 35 to
63 turns. Audit auditors spent a third of their reads on record views. The orchestrator ran the queue in an Opus session. Two
review shapes ran side by side, and the full one added a review, a settle and a re-review (about 3 units each) to every unit. Step 3 ran two passes everywhere.

Change (proposals in `.corpus-work/cost-analysis/attempt3-proposals.md`; user: "Apply all seven"):
1. Agent types `corpus-worker` and `corpus-judge` with only the tools a unit needs; headless runs use `--strict-mcp-config`.
2. Briefs: work in few turns. `wave.py` reports turns per unit from `run.json` and lists the units above 1.5 times the median.
3. Audit: `audit/index.tsv` for source auditors, and a packet of records for record auditors. `packets.py` puts each variation
   table once per packet, not once per record.
4. `dispatch.py` runs the queue by script, through headless workers, and stops on the first exception.
5. One review shape for every produce step: the in-unit check, then the sampled re-review.
6. A rerun starts pre-flight from the last frozen rules, keys, locators and writers, with a one-area pilot.
7. Step 3 runs two passes only in the pilot when pass 2 adds under 10%.

Expected: about 1,900 to 2,100 units for an ext4 rerun, against about 2,800 on the skills before this change.

### SI-105: what the first ext4 fixture taught (applied; items 6 and 21 wait on the user)
**Found by** the first trial of corpus-build: one fixture, `ext4-4k-pilot` (three cases, LKL 6.18 through lklfuse), built end to end on
branch `ext4-attempt-2` (commits 2857ea1, e85a0eb). Its report, `.corpus-work/ext4/fixture-1-report.md` in that worktree, lists 24
skill and spec problems with proposed changes.
**Decision** (user, 12 December 2026: "apply the learnings from the first fixture", with the choices below; two later user rules
during the pass): every value the driver and the dump tools expose goes in the view and the registry ("record more values rather
than fewer"); the ext4 environment is a QEMU/KVM VM inside WSL booting a pinned mainline kernel (v7.3; `tools/corpus/linux-vm/`),
and LKL is dropped (SI-102 superseded).
**Per item** of the report:
1. Applied. corpus-build, Workers: the Environment unit builds the first fixture end to end, with up to three cases; its scripts are
   what later units use.
2. Applied. `build.*` is named in corpus-build's Output, Workers and section 3, and in environments.md.
3. Applied. `tools/corpus/common/content.py` brought from `ext4-attempt-2` with its own tests (a known answer from the pilot's view);
   fixture.md section 4 states the rule: identity is the file's path, the seed of a fixture is its slug.
4. Applied. conventions section 4: the trigger gets `$SEED` and `$CONTENT`.
5. Applied. conventions section 4: a proof starts with `# view-fields:`, which observe copies into the claim's `fields`.
6. Applied, review open. The Environment unit writes `rules.md` section 8 with the first fixture and the user reviews it with the
   fixture's report; rules-template section 8 gains a Source column (`reader` or `dump`), the "record more values" rule and an
   open-tasks line; `lint-fixture.py` rejects a registry without the Source column. **Open:** the user ratifies ext4's five keys,
   and ext4's section 8 (on `ext4-attempt-2`) gets the Source column.
7. Applied. `fixture-log.py` and `.ps1`: `start -- <cmd>` and `stop` log a process that runs across other entries (argv, pid,
   start, end, exit code, `killed`); the schema has the `start` and `stop` kinds; `lint-fixture.py` flags one never stopped.
8. Adapted. fixture.md section 4 allows a scoped key whose source is the dump when the registry says so; the second oracle cannot
   check it. The liblkl helper is not needed: in the VM the driver gives statx, `FS_IOC_GETFLAGS` and FIEMAP directly. **Open task
   of the ext4 rules** (text for section 8's open-tasks line, to add on the ext4 catalog's branch): "`ext4:flags` and
   `ext4:extent_depth` come from the dump because the pilot observed through FUSE; in the build VM the observe script reads them
   from the driver (`FS_IOC_GETFLAGS`, FIEMAP) and adds `btime` from statx, and the registry's source becomes `reader`."
9. Applied. fixture.md section 4: volume keys may come from the dump tool; `sector_size` only where the format or container has one.
10. Applied. `driver-created` covers objects the format tool or the driver makes on its own (root, `lost+found`).
11. Applied. A key that does not apply to the entry's type is `null`; `lint-fixture.py` reports `key-left-out`.
12. Applied. fixture.md section 7 and `compare.py`: `dump_self_inconsistent` (raw, rendering, decoded value, cause) is counted and
    does not fail; an entry without a cause fails the fixture.
13. Applied. The observation carries `proof: {subject, control}`; `compare.py` fails a case whose control passes (`control-passes`)
    or that has no proof exit codes.
14. Applied as proposed: values stay with the claims; `# view-expect:` is noted in fixture.md section 7 as future work only.
15. Applied. corpus-build section 5 and record-format section 10: a differing word in a packed fixture is diagnosed on an isolated
    scratch fixture first; `compare.py` reports `*-word-packed` and compares the case's `isolated` words when they are given.
16. Applied. fixture.md section 7: the view, the reader word and the checker word come from separate runs on separate copies.
17. Applied. The manifest's case entry gets `variant` (schema and fixture.md section 3), copied from `packing.json`.
18. Applied. record-format version 4: `trigger`, `proof`, `expected.observed` and the `producible_by` vocabulary defined (section 2),
    the path from observation to record (section 10), change log entry.
19. Applied. New `prove.py --manifest --observation --catalog --unit`: runs compare, writes `out.jsonl`, `log.md` with its
    `RECORDS` line and `failing.txt`.
20. Applied. The build record gets a structured `configuration` (size, format command, mount options; required by the schema);
    the packing plan is committed as `catalog/<fs>/packing.json`; new `pack.py` does the greedy placement of DESIGN (requires /
    excludes, variants as items, own fixtures for state, core-structure, refused or repaired cases and invariant break elements;
    stable slugs on a rerun; `--check`). The conflict rule of record-format section 6 compares the name before `=`, which cannot
    tell `-I 256` from `-I 128`: `pack.py` treats a numeric value and the keys in `--single` as one-valued.
21. **Open, for the user:** the pinned environment against `sources.json`. The VM decision answers the driver half (v7.3);
    `sources.json` `environment` and ext4 `rules.md` section 4 are not touched by this pass.
22. Applied. environments.md: every format-time setting explicit, `MKE2FS_CONFIG` pinned, no size-based `mke2fs.conf` types.
23. Applied. conventions section 0: for a format's first fixture the user reviews the report instead of a batch review.
24. Applied, adapted to the VM. environments.md records what the pilot confirmed (WSL2 6.6 has `/dev/fuse` and loop devices; the
    kernel log of every mount is kept; `wsl.exe -- bash -c` expands `$`, so run script files, `MSYS_NO_PATHCONV=1` from Git Bash);
    the lklfuse `-f` note is kept as history.
**What the new rules flag on the pilot fixture.** `lint-fixture.py` with this schema: 2 problems, `build-schema` (no
`configuration` in the build record) and `registry-source` (ext4's section 8 has no Source column). No key left out, no foreign
seed, no unpaired start (the pilot logged its mounts as notes). `compare.py`: 3 cases pass, 2 dump self-inconsistencies counted (the
1950 mtime and atime), every control exits 1. `prove.py` reproduces the hand-made merge unit's Phase 2 fields.

**Items 25–34 applied (2026-12-12).** From the rebuild of `ext4-4k-pilot` on the build VM (report section "Rebuild on the build VM");
the user said "fix whatever". Tools and tests are committed; the skill files are staged in `.corpus-work/skills-edit7/staged/`.
25. Applied. `pack.py` ties a prose variant to the option value it names (a whole token equal to a value of the fixture's
    configuration) and leaves it out of the fixture's `variants` when it names none; `lint-fixture.py` reports `variant-config`
    for a manifest `variant` that disagrees with the build record's `configuration` (a setting variant that is not the
    configuration's value, a prose value that is only a size the configuration does not hold). Shared helper in `fixturelib.py`.
26. Applied. record-format version 5: a `see` variant (a cross-reference); `pack.py` makes no item of it; `lint-catalog.py` accepts
    `see` and reports a `prose` variant whose every value names a case. **Open:** ext4's catalog still has such prose variants
    (EXT4-EXTENTS-004 and others); a fix pass renames the key.
27. Applied. `pack.py --cases ID,...` (records, invariants) writes `catalog/<fs>/packing-pilot.json` unless `--out FILE` says
    otherwise; an ID not in the catalog is exit 2. `--out` already existed.
28. Applied. rules-template section 8 has the kinds `named`, `number`, `text` and `object`; `lint-fixture.py` reports `key-kind`
    for a `number` key holding a non-number (a list of numbers passes), an `object` key holding anything but a list or an object,
    or a kind outside the four. `null` fits every kind.
29. No kernel change. `/proc/fs/ext4/<dev>/options` and `mb_groups` are in the v7.3 VM kernel: `CONFIG_PROC_FS=y`, and
    `fs/ext4/sysfs.c` creates them (with `mb_stats`, `mb_structs_summary`, `es_shrinker_info`, `fc_info`) for every mounted ext4. The
    folder is `/proc/fs/ext4/vda/`, only while mounted; a proc file has size 0, so a `test -s` says empty. `smoke.sh` now checks
    both files (verified in the VM). environments.md says so.
30. Applied. rules-template section 8: dump-only keys are a known class; the kprobe or bpftrace helper is a note, not a task.
31. Applied. `vm-run.sh --keep-job DIR` copies `/job` to DIR whatever the outcome (tested in the VM); the linux-vm README
    states the stdout contract; environments.md points to it.
32. Applied. fixture.md section 5: a VM's merged entries are the per-case record, the host `vm-run.sh` entry the envelope.
33. Applied. fixture.md section 5 and corpus-build section 3: `start`/`stop` is for a process that outlives other logged entries; a
    VM per job is a `run`.
34. Applied. `lint-fixture.py` reports `registry-row` for a registry row whose number of cells differs from the header's (write
    `\|` for a bar in a cell).
**What the new rules flag on the pilot fixture** (as it stands on `ext4-attempt-2`, rebuilt on the VM): `lint-fixture.py`, 1 fixture,
0 problems. The two things the rebuild had hand-fixed (EXTENTS-004's "block size 1024" against `-b 4096`; the `|` in a registry
encoding) are now reported by `variant-config` and `registry-row` if they come back. `pack.py --cases` on the pilot's three cases
in the full ext4 catalog (no `--base`) gives 7 fixtures and leaves out 20 prose variants that name no configuration value.
**Note.** `lint-catalog.py` still has `RECORD_FORMAT = 2`, behind the record format's own version (now 5); not changed here.

### SI-106: each catalog's scripts and guidance in skills named by the catalog (applied)
**Found by** the user, 12 December 2026: the format scripts lived in `tools/corpus/<fs>/` on the catalog branches only, the build VM
in `tools/corpus/linux-vm/`, and the ext4 build machine had been set up by hand (WSL packages, e2fsprogs in `/opt/corpus`, the v7.3
kernel, `/opt/corpus/vm`, `/job`), so another machine could not see the project's shape.
**Decision** (user, 12 December 2026): catalog-specific scripts and guidance belong in the skills folder, in skills named by the
catalog, as many per catalog as needed: "We just need to, roughly, be able to reproduce this on another machine. An agent there
will be able to fix dependencies, but at least the rough shape of the project (skills, scripts, ...) should be available." Shared
tooling stays in `tools/corpus/common/`.
**Applied** (on `feature/corpus-skills`):
- `corpus-ext4`: `scripts/` holds the plug-in, fetch, `anchors/`, `invariants/`, `make-keys.py`, `make-locators.py`, `envlib.py`,
  `prepare.py`, `build.py`, `observe.py`, `vmjob.py`, `tests/`, and `vm/` (`vm-run.sh`, `init.sh`); SKILL.md has the ext4
  particulars (every format option explicit, debugfs's 1950-as-2086, driver and dump keys, `/proc/fs/ext4/<dev>/` only while
  mounted, how to run prepare, build and observe, the VM's stdout contract).
- `corpus-ext4-setup`: `setup-wsl-tools.sh` (the packages and e2fsprogs 1.47.4; the LKL part removed), `setup-vm-kernel.sh`, a new
  `install-vm.sh`, and `smoke.sh` as the done check; all rerunnable, `env.tsv` rows replaced, not appended. SKILL.md lists the
  steps, the pins (kernel 7.3 with its tarball SHA-256) and that downloads need the user's approval.
- `corpus-vhdx`: the VHDX scripts; SKILL.md has the VHDX rules and a "machine setup (not yet built)" section from SI-070, SI-074,
  SI-052 and SI-051.
- Triggers and proofs are case data: `catalog/<fs>/triggers/` and `proofs/` (record-format section 2, conventions sections 1 and 4,
  `prove.py`, the ext4 scripts). `gitrel.load_plugin` reads `.claude/skills/corpus-<fs>/scripts/plugin.py`.
- Left out, in git history only: the one-off migrations (ext4 `migrate_catalog.py`, `migrate-structures.py`; VHDX
  `migrate_catalog.py`, `migrate_v2_*.py`). `tools/corpus/linux-vm/` is removed.
- `lint-catalog.py` checks record-format version 5 (`RECORD_FORMAT`, behind since SI-105).
- `.claude/skills/README.md` has "Starting on a new machine".
**Left for the catalog branches after they merge this:** delete their `tools/corpus/<fs>/`; move `tools/corpus/ext4/triggers/`,
`proofs/` and `packing-pilot.json` into `catalog/ext4/` and rewrite the records' `trigger` and `proof` paths and `sources.json`
`environment` (which names `tools/corpus/linux-vm/`); migrate both catalogs to record-format 5 (the `rules.md` version line, and
for ext4 the 19 prose variants that only point at other cases, which become `see` variants).

### SI-107: unbuildable routes from options and inputs the writer does not take (applied)

SquashFS audit wave 1: 7 of 11 major findings were `unbuildable`, more than a third (corpus-audit step 7). Three mechanisms:
sqfstar routes with mksquashfs's `-noappend` (sqfstar takes `-force`; 42 records, 2 of them in the fix units, 40 by script), user.* xattrs added by `-xattrs-add` or a
pseudo file on inode types other than file and directory (mksquashfs drops them), and a gensquashfs file-list line with a keyword
the parser does not have (`pipe`, not `fifo`). The step that should have caught them is corpus-discover step 4: options were
written from memory of the sibling tool, and inputs without checking the writer's filters. Change: `lint-catalog.py` checks each
latest-era writer route's options against `keys.tsv` (`option-key`, when keys.tsv lists that writer; bundled short flags pass
when each letter is a key); corpus-discover step 4 says options come from that writer's own option set and inputs go through
its filters; corpus-squashfs `make_keys.py` keys sqfstar's compressor options and getopt tools' short letters. Limits: only writers that keys.tsv names (ext4's `mke2fs` routes are keyed as `mkfs.ext4` and pass unchecked), latest-era routes only, and `-X` compressor options are not tied to the `-comp` chosen. The check flags one ext4 route, EXT4-RESIZE-009 build[1], whose options list mixes the mkfs preparation options (`-O`, `-E`) into a resize2fs route; left to the ext4 catalog.

### SI-108: image values taken from a sibling writer's rule (applied)

SquashFS audit wave 3: 4 of 7 major findings were `wrong-layout`, and `unbuildable` recurred in every wave (7, 1 and 3 majors).
Three of the four layout faults had one mechanism: mksquashfs routes stating superblock flag NO_XATTRS (0x0200), which
squashfs-tools sets only with `-no-xattrs` (built with XATTR_DEFAULT=1), while gensquashfs keeps it set when no xattr table is
written. The trace (`traces/mksquashfs.md`) had the rule; elaboration did not apply it. The wave-3 unbuildable faults were also
trace rules not applied (sparse detection by `st_blocks`, sort-file line syntax, tar2sqfs's fragment condition). Change:
corpus-discover step 4 says every value a record states about the image comes from that writer's trace with its build-time
defaults, never from a sibling writer's rule; one fix unit checked the 22 other records that state the flag.

### SI-109: verdicts and driver writes taken from one check instead of the whole path (applied)

XFS audit wave 1: 112 major findings, 42 of them `wrong-behaviour`, more than a third (corpus-audit step 7). In 27 of the 42 the
trace was right and not applied, in 15 it was silent, in none plainly wrong. Main mechanisms over all major findings: a rule not
tested against the variants it covers (16); reader recovery and skip branches never enumerated (15); a verdict read from the targeted
check while an earlier gate or recount decides (15); run-time behaviour of the driver as writer asserted without a trace (14: there
were traces for the format tool, the debug tool and both readers, none for the driver, which 428 cases use as writer); offsets
or byte order from memory (10). Change: the `elaborate` and `inv-elaborate` kinds walk `expected` from mount or the checker's first
phase, test a rule against each covered variant, and take driver writes from a writer trace or a source line. XFS gets four
`writer-kernel-*` traces. Limits: enumeration of recovery branches has no script; wave 2 attacks every source slice for them.

### SI-110: run the builds, mounts and breaks before the last audit waves (applied)

SquashFS audit wave 5 (58 Opus auditors, every source slice) still confirmed 86 major findings after four waves had been accepted.
Many were claims about what a writer's options make or what the kernel does, which a run settles in seconds and reading settles
badly. Three harness runs then checked every record: each build route was built and its bytes read back (1149 routes), each image
mounted on Linux 7.3 (1146 routes), each invariant's break applied and mounted (163 breaks). They found about 35, 10 and 47
problems, among them kernel behaviour that several rounds of reading had confirmed (a 256-byte directory entry name is looked up
without error). Change: `corpus-squashfs` holds the harness (`scripts/buildcheck/`), and corpus-audit says to run such a check, where
the format's tools and driver are open and scriptable, before the last waves, and to aim those waves at what a run cannot show:
missing forms, case or invariant, rules too wide or too narrow. Where a run and the reading differ, the run wins. Limits: a check run by
the same project that wrote the records can share its misreading of the form, so 24 random recipes were read independently; the
break recipes are not in the repository yet; `audit-seed.py` still deals out binary files in the source trees as slices.

A headless worker that was refused writes under `.claude` made them through a script instead. The change was reverted. corpus-unit now
says that a refused action stays refused: the worker finishes without it and reports it. Units whose output belongs under
`.claude` write it to their own folder, and the orchestrating session installs it.

### SI-111: prune the invariants with the reader test before their breaks are run and built (applied)

XFS, UDF and LVM2 reached 848, 378 and 545 live invariants with 2,838 breaks (ext4: 314 with 319). A sample showed near-repeats (five
invalid file types under one rule), padding fields, and rules about structures that only a writer or checker opens. The user decided to
prune the rules before choosing images. Change: corpus-invariants has a reader test with six classes; pruned rules are listed in
`catalog/<fs>/pruned.tsv`. `not-detected` is not a reason to prune, since a silent wrong result is what a reader most needs a test for.

### Phase 1 faults the UDF audit and runs showed (recorded; no skill changed)

- **Unbuildable builds.** 32 of the 67 confirmed findings of UDF audit wave 1 were builds that can't produce their form. Most came from
  nine mechanisms of the writer or reader that the traces had missed or the records hadn't applied (what mkudffs does at revision 2.50,
  the allocation type a mount option picks, the sparing table size, the 1.50 VAT in the ICB). Reading didn't catch them and running
  every build did, which supports SI-110: run the builds before the first audit wave.
- **`requires` holding a choice.** Two lines of the UDF rules file made units write a labelled choice (an image size, a free name) in
  `requires` as if the form needed it, in 294 cases. Phase 2 plans fixtures from `requires`, so each one would have forced a separate
  fixture. Rules 1.2 withdraws the lines and the cases were corrected. `requires` names only what the form can't exist without.

### SI-112: an image must expose a wrong reader, not only hold the form (applied)

An independent look at 40 cases in 28 of UDF's new images found every word right, but five images that hold a form without testing it:
a sparing entry that remaps blocks nobody reads, a "deleted file" that never existed, a fallback copy that only covers an empty root,
and two old revisions set in some structures only. The case rules passed, because they look for the form. Change: corpus-build asks each
design for the likely mistake and what differs then (`shows`).

### SI-113: an image of a broken form must show what a careless reader gets wrong (applied)

An independent look at 18 of UDF's first 32 images of broken forms, before the other 237 were built, found every edit in place, but
faults that would repeat: spoiled copies that say the same as the good one (ANCHOR-002, SPARING-004, META-001, META-010), zeros behind a
bound (FE-012, SYMLINK-001, AD-001), a file refused by an earlier check than the rule's (FID-005), stale values that break further rules
(AD-001, PMAP-026), and accepted words that were never observed. Change: corpus-build has a list for images of broken forms. A format's
first batch of about 30 is sampled before the rest is built.

### SI-114: auditors write down what they noticed and did not report (applied)

SquashFS gave auditors 13 mistakes that an earlier wave had found. Two Sonnet auditors found 1, two Opus auditors 2, two Sonnet auditors
with a lighter load 0, and pairs that wrote the facts down before they saw the catalog 0. The pairs had marked 57 facts as missing and
reported none; at least two of them bear on the 13. Elsewhere a record passed because its rule used the same words, while its break or
expected result was wrong. The earlier wave had found 8 of the 13 through record auditors or auditors of other files. Change: a `noticed.tsv`
per auditor, read by one Opus unit per wave; a fact is covered only when every field that depends on it is right; more record auditors once
every slice was attacked. Whether Opus auditors are worth their cost is open (4 real findings against 1, two auditors each). None of these
changes has been measured yet.

### SI-115: a renumbering refuses short forms of IDs and keeps its map (applied)

`renumber.py` rewrites full IDs only. SquashFS had about 570 short forms (`DIRIDX-003`, `FRAG-006/007`, `(021)`, IDs built in code), and
its first renumbering on 2026-12-19 had already left some of them naming another record. Change: the script stops while short forms are
left and lists them, rewrites the format's own skill with the catalog, and stops while another file names an ID that changes
(`--follow` or `--leave-outside`); with `--keep-map` the map is
committed as `renumbered.tsv` (before, no map was). `not-ids.tsv` holds the numbers that only look like IDs. IDs are written in full.

### SI-116: no renumbering once a format has images (applied)

UDF and LVM2 had images before their catalogs ended. LVM2 was renumbered all the same: 169 of its 176 images hold IDs as names of
volumes and groups, and 475 of those names became the ID of another live record. It went back to its old IDs; UDF kept its own.
Change: conventions section 2 and `corpus-pipeline` forbid it. A format renumbers only while it has no image; else IDs are permanent, with gaps.

### SI-117: what makes a wrong reader a proof, and what a break spoils (applied)

Two reviews on 2026-12-22. UDF: 5 of 17 sampled proofs did not hold (a reader that differed on every image, two empty files taken for
each other, a place with nothing in it, a right reader against the text of the standard, a reader made to fit). LVM2: on 21 of the first
33 broken images a reader that skips the check returned the right data, because the check was spoiled and not what it protects; on 18 of
29 every reader "proved" the claim, because the right reader lacked the check. Change: corpus-build says what a proof needs and what to
spoil. LVM2's other 464 breaks wait for the new method. SquashFS's review the same day added the valid forms: two readers that refused 40
and 34 of 41 images had "proved" cases whose table they never reached, so agreement on a sibling and the place of the first wrong read count too.
FAT's review on 2026-12-23: two designs overwrote the live root folder to give a careless reader something to find; Linux's own choices counted
as proofs; labels were compared with nothing but our own reader.
SquashFS's second review the same day: about 116 siblings lacked the whole structure, and readers of valid images that Linux refuses counted as wrong.
LVM2's last review: four readers skip a cross-check besides the check in question; as only cache_check makes it, that is still one plausible mistake.

### SI-118: what UDF, SquashFS and LVM2 cost, and what changes (applied)

Measured on 2026-12-23 from the session logs and build records of the three finished formats (cost in input-equivalent tokens, not weighted by
model): about half of Phase 1 went into the audit loop (auditors, judges, fixes), 9 to 19% into writing and sorting rules, of which a third or
more were pruned afterwards; a fifth of the workers' cost was the surcharge of a one-hour cache that a run of minutes doesn't use, and only 123 of 52,195
calls came later than five minutes after the one before. Checking one fixture asked the drive about every file in the folder three times, some two thirds
of its run time in WSL. An XFS loop started the dispatcher 500 times on a step whose budget was spent. FAT's designs were held against
their records only after half the images were built. Change: the reader test before elaboration (corpus-invariants); few reports, and
loops that end themselves (conventions section 0); designs held against records before the bulk (corpus-build); workers cache for five minutes and
`dispatch.py` names steps at their budget; `lint-fixture.py` lists the folder once.

### SI-119: a blind gap review after Phase 2 (applied)

User, 2026-12-24: before release, new agents reinterpret each format to find gaps nobody noticed, as such a review of ext4 once found many. Audit waves
start from the catalog and share its blind spots, and all five new formats stopped at a wave limit, not at a clean wave. Change: corpus-audit has a third
mode, in which workers list a reader's needs from the sources without the catalog, others match the lists against it, and judges rule on what is left.

### SI-120: XFS's audit: missing forms and builds that do not work (applied: the run of the command lines, by SI-131)

XFS's second audit wave (2026-12-23, 71 auditors, 132 confirmed findings, 96 major) had two types above a third of the major findings: `missing-form`
38 and `unbuildable` 34. The builds were read from source and not run in Phase 1. A script then ran every complete `mkfs.xfs` line of the live
cases (497) on the pinned release in minutes: 55 were refused in 41 cases, most for one mechanism (`file=1` on the log or realtime
device truncates the file to 0 bytes), and 2 after the fixes, both placeholders in prose. Proposal: corpus-discover step 4 ends with that run for each
writer whose command line a script can read from `build`, on sparse files; and a second pass over the anchors no case cites comes before the audit.
Two judges on the duplicate pairs also paid: 59 of 504 pairs were called duplicates, the second judge refused or narrowed part of them.

### SI-121: each manifest says what a right reader does (applied to the tools; the sets follow)

User, 2026-12-24: from a fixture alone nobody could tell which case it tests, that a refusal is right, which other answers are, or which mistake it catches.
Change: `expect` in the manifest (fixture.md section 3.1), one entry for each case a disk was built for, with words that a program decides pass or fail from;
generated by `expect.py` from the catalog, with `expect.tsv` for what no source says. Tried on 3195 fixtures of six formats (6062 entries) before any manifest was
changed. Linux, the checker and the catalog record decide which other answers are right, never another reader; an entry
that accepts what its wrong reader shows is not called proven. The user page has the comparison as code, and a test runs that code over the sets. A disk is refused whole, so one entry that accepts `refuses`
excuses it, and its other cases count as not tested. From the first sketch: `open` is a word per view, for 92 XFS volumes open as they lie and most breaks of the log are refused in the replay only; "matches the
listing" is `reads-as-valid`, a word that exists; a break has `edit`; other answers are `accept`, words or one object's field. The manifest keeps version 6:
the key is optional, and no older tool reads it wrongly.

### SI-122: reviewing has an end (applied)

User, 2026-12-24: every further round finds something, and rounds that redid a whole section kept producing new faults; the process needs a fail-safe that ends it, balanced against leaving
errors in. Seen in the blind reviews, serious groups per 10,000 source lines, first and second round: ext4 3.0 and 1.6, LVM2 6.5 and 2.0, FAT 2.0 and 1.4: falling, not to zero. Each
kind of review had its own limit, but nothing limited them together, said what to do when the rate doesn't fall, or kept a settled disagreement from coming back as an error. Change: conventions section 0, "Reviewing ends".

### SI-123: the right answer comes from an order of truth, not from Linux (applied to the tools and rules; the sets follow)

User, 2026-12-24: without a single source of truth, what is true? Agreed: what we wrote on the disk; then the source that defines the format; then programs that agree. A study of 40 disputed
cases and 10 controls had found that Linux's output, taken as the answer, was wrong in 6 of the 11 that have one answer, and that `accept` was right in only 14 of 40, mostly for want of a value.
Change: conventions section 5 has the order, corpus-build decides the answer before the build, `written.py` holds every value that a build log asked for against the view (six sets in about two
minutes), and `expect` can correct a listing (`right`, `open`, `linux`, `free`, `basis`) without touching what was observed. An answer belongs to a case and holds on every disk that contains it.
Not done: labels "settled" given by a program. Two blind answers agreed on one answer in 13 of 31 cases that have several.

### SI-124: components are tested, not combinations (applied)

User, 2026-12-24, looking ahead to btrfs, a filesystem and a storage manager in one: once the trees are right they need no test under every replication, nor every name under every recovery. The interaction
step asked only whether two features share bytes. Change: corpus-discover, Interactions: a pair is a case only when a reader that has both parts right alone can get the pair wrong, and the record names the mistake.

### SI-125: one list for each format of the fields that are not compared (applied)

2026-12-25, from the settled answers: hundreds of them name the same fields as not comparable (free counts, mount options, flags of the mount), because these say something about the running Linux and not about the disk.
Change: `catalog/<format>/not-compared.tsv` (`field`, `where`, `why`) names them once, `expect.py` puts them into each block as `not_compared`, and a comparison skips them except where `right` corrects the field. A field that the disk alone decides stays compared, such as `statfs_files` of ext4.
With it, from the review of apply-answers.py: a `*` correction holds only on disks made for the case, two corrections of one field have to agree, a value corrected to null has to be null or missing, and a volume that may be refused or read is compared with the lines in `right` when a reader opens it.

### SI-126: a correction for one of several lines with one path (applied)

2026-12-25: a broken folder with one name twice gives two lines with one path, and Linux looks the second up by its name, so it shows the first object twice. A block could not say which line a value is for, and a reader that follows each entry failed.
Change: `nth` in an object of `right`, `accept` and `free`, the line's place among those of its path in the listing. A reader's lines of one path are paired with the right ones so that the fewest differences are left, since the order of equal names says nothing.

### SI-127: one definitive answer for each case, and a checksum is a matter of strictness (applied to the tools and rules; the sets follow)

User, 2026-12-25: every case has one definitive answer, except that a fault is reported by a strict reader and not by a lenient one; no going back and forth between readings of what a case might mean. The order of truth
(SI-123) picks the value, and that another reader does it differently adds none. Checksums follow one rule of the corpus for all formats, not each driver's habit: lenient, what the bytes give; strict, what does not match is not
handed on. The reason: consistency across file systems, which readers written independently of each other do not offer, and which one library that applies the same rules to all of them can.
Before, `accept` was an open list, and `reads-as-valid` in it let any content through on an object of which the listing has only an error.
Change: an entry has `lenient` beside a fault in `result`, a list of changes to the listing with exact values; `not_compared` takes a field of one object. `judge` and the user page hold a reader to one of the two answers for each case,
`strict` to the first alone. `expect.py --check` counts what is not yet so, and `--one-answer` fails on it. `accept` and `free` stay readable until the six sets are converted, and then go.
A fault reported for more than the damaged part, a folder above or the whole volume, is accepted and never required when every entry of the disk is a fault, with or without `lenient`; beside a case that can be read it is wrong,
and it never excuses an object that is not on the disk. With a sound second copy there is one answer and no `lenient`. A case that is no `INV` can have a `lenient` too: the fault decides, not the ID.
For the set-wide rulings `not_compared` also takes one type of object, one view, and an object's name (with `below`, all names below a folder: encrypted names without the key, where the same tree has to be there under any names), `not-compared.tsv` one path or type, and an entry the path `volume` for a fault in the volume's own fields.

### SI-128: one test for when a fault has a lenient answer (applied)

A review of 40 answers settled by hand (ext4, LVM) found every `result` right and five faults whose lenient answer was missing or incomplete; faults of the same kind had one in some places and not in others.
The test in fixture.md 3.1 was written down, and each of the 463 fault entries without a lenient answer in the six sets was checked against it once: 213 got one. A sample of 30 of these had three wrong, all built on a value that is stored nowhere or contradicted; so the test says what certain means, and the 213 were held to that once more.
With it go the rulings of the pass of SI-127 that hold for every format: stored names that a path cannot hold, names that cannot be known, the same name twice (user, 2026-12-25), the same bytes with the same answer, and the form of a fault in a folder's attributes.

### SI-129: one view for each fixture (applied)

User, 2026-12-26: "one view per fixture. The complexity of 'some times two views' is too much." A disk with a log had two, the volume as it lies and after the replay (100 of ext4, 96 of XFS), and every rule, script and test had to say which.
The view is now what a correct reader shows of the volume: with its log replayed. A reader that does not replay logs fails the disks whose log changes something, which is the right verdict. For the 196 the replayed view became `<slug>.view.jsonl`; no disk and no answer changed (compared for all 3,269 fixtures).
Removed: the view as it lies (it stays inside observe.py), `<slug>.<reading>.view.jsonl`, `reading` in the manifest and in every object of `expect`, a word of `open` per view, `content_replayed` in designs, and the unused `accept` and `free` (SI-127). 18 ext4 disks whose log cannot be replayed keep the listing without it, since their lenient answer is based on that.

### SI-130: one shared branch, and one branch per corpus on top of it (applied)

User, 2026-12-26: seven branches, one for what is shared and, stacked on it, one for each corpus that adds only its own files, each a few commits in logical groups.
Before, the shared files and the ext4 corpus were one branch, the other five were branched from it, and common files had been changed on single corpus branches.
Change: those changes are combined on `corpus-shared`; the build VM runtime and the base machine setup, which every format uses, went from ext4's skills to `corpus-base-setup`. Build logs keep the paths that were run, except that `corpus-ext4/scripts/vm/` in one UDF log follows the move, since a replay needs it.
The rule for later changes is in `.claude/skills/README.md`, "Branches".

### SI-131: scope first for btrfs, exFAT and ISO 9660 (applied)

User, 2026-12-27: phase 1 of three new formats runs in parallel, scoped better than the first six. XFS had retired 592 rules, 426 of them because they were out of scope, most after they had been written.
Change: a stub names the reader's mistake it catches, or is not written (corpus-discover step 3); every writer command line runs once before the audit (step 4a, from SI-120). As before: two pilot
areas, all scope questions to the user at once, then frozen rules; the reader test before rules are elaborated (SI-118); components, not combinations (SI-124); three audit waves at most (SI-122).
Starting scopes the user approved. btrfs: trees, files, subvolumes and snapshots, compression, checksum types, each RAID layout with a few simple files, missing devices, log replay; not send
streams, balance and other operations, or layouts multiplied by file cases. exFAT: boot region, FAT and bitmap, directory entries, names and up-case table, timestamps, damaged forms; not TexFAT,
except how a plain reader treats such a volume. ISO 9660: the base format, Joliet, Rock Ridge, multi-session, El Torito, files in several extents; not the UDF half of a bridge disc, audio tracks or HFS hybrids.

### SI-132: scope answers for btrfs, exFAT and ISO 9660 (decided; each `rules.md` and the shared files follow)

User, 2026-12-27, after two pilot areas per format: all nine combined proposals accepted, downloads included.

1. Valid or damaged: the defining specification decides (exFAT: Microsoft's; ISO 9660: ECMA-119 and its extension documents), also where Linux or a checker disagrees. What it allows is valid even if no known writer
   makes it; such a form is made by editing bytes. exFAT: a forbidden boot-sector value is refused, a forbidden value elsewhere reads as Linux reads it. ISO 9660: a forbidden form is a fault, strict readers report it and
   lenient ones read on with the exact values; a rule whose only answer is Linux's habit is dropped unless a document or two unrelated programs agree. btrfs has no such specification: Linux decides.
2. Where the data can still be had, reading it is the right answer: a btrfs set with a missing device gives all files that copies or parity cover and an error for exactly the lost data; exFAT with a damaged main boot region and a
   good backup gives the files. A btrfs sprout without its seed stays refused.
3. TexFAT in a plain reader: two valid images, one per value of the ActiveFat flag, answered from the active copy.
4. Names and views. ISO 9660: one listing, Rock Ridge, else Joliet, else enhanced, else plain; plain names in recorded case without `;1` and without a final dot; owner and mode not compared without Rock Ridge. btrfs: the listing
   starts at the top level with every subvolume as a folder, and the default subvolume is a value of the volume.
5. ISO 9660 beyond a listing: lines for boot entries, manifest fields `tree`, `trees` and `session_start`; the listing is always the last session. Path tables only where a fault changes the listing.
6. Small extras in. btrfs: verity (2 cases, 1 rule), about 3 volumes from btrfs-convert, one 64 KiB-sector volume, the 5 stray-device cases (content only), one case and one rule for each structure only writers need, one case for
   each way of recovering with the layouts as variants. exFAT: a cut-short up-case table, a partition entry in the boot sector. ISO 9660: zisofs (about 6 cases), one disc with a USB partition table.
7. Out. btrfs: experimental features (one rule: an unknown feature is refused), zoned volumes. ISO 9660: High Sierra, Acorn names, raw 2352-byte images, sets of several discs; AAIP, Apple and XA entries only as something to step over.
8. Oldest versions: btrfs Linux 2.6.31, exFAT Linux 5.7 (two older forms by byte edits), ISO 9660 the 2nd edition of 1987 and Rock Ridge 1.09.
9. Downloads, read only, never committed: Rock Ridge 1.12, SUSP 1.12 and El Torito 1.0 as PDFs; the sources of FatFs, ntfs2btrfs and WinBtrfs.

Small btrfs questions settled as proposed: 1 GiB unless a record says otherwise; 16 KiB nodes where counts depend on it; the encryption bit stays one case; a tree block across a stripe boundary is a rule; an interrupted replace is made
by stopping a real one. The orchestrator moved the btrfs kernel forward: it is built during Phase 1, since 32 pilot command lines need a mount before the audit.

### SI-133: shared fixes after the first pilots of btrfs, exFAT and ISO 9660 (applied)

The three pilots reported where the shared skills and scripts were wrong, silent or slow. Changed:

- Record-format section 8 has the case of SI-132 item 1: a specification that decides, with or without a checker. A case and a rule for one state are merged by that section. Formats whose `rules.md` names no such
  specification are placed as before.
- Every stub that can become a case or a rule names its mistake, by the defining source or by agreement of unrelated programs; the scripts refuse one without. Old records are not touched.
- Rules take the reader test before they enter the catalog (kind `rule-classes`, `assemble-stubs.py --classes`). An elaborator checks that the careless reader's result differs on that very image, and that the base disk does not hide it.
- Writers' command lines have a kind (`run`), and the format's tools are installed in pre-flight.
- No `ref:` in stubs; a reference into an area without IDs is held as a lead instead of becoming a unit that must fail.
- New scripts for what each run had written itself: `apply-pass-review.py`, `case-to-rule.py`, `results-check.py`. Chunks fill across the features of an area; `union.py` no longer prints a recall that is none; `wave.py` adds a commit trailer.
- Sources are fetched one unit each, with retries, and found by their name in `sources.json`, not the repository's. Section pointers work into Markdown specifications.
- Manifest fields `tree`, `trees`, `session_start` and boot lines in a view (SI-132 item 5); both optional, so no schema version changed.

### SI-134: the six finished catalogs were reduced by today's rules (applied)

User, 2026-12-27: ext4 has far more cases than today's rules would give; do the same for the other five, list every case to take away, and after sign-off take them away with their fixtures and all that belongs to them.
Before, the six catalogs were written before the rules on the reader test (SI-118), components instead of combinations (SI-124) and scope first (SI-131).
Method (`BRIEF.md`, `PLAN.md` in `.corpus-work/reduce-2026-12-27/`, not committed). Every live case got the first verdict that applied: only a writer or checker needs the structure (one plain case for each stays); no mistake
a user would see; a combination of parts tested alone; the same code with another number; the same mistake as a kept case; a damage rule by record-format section 8; outside the format's scope; else kept. A limit of the format
is not "another number" unless a kept case sits at it, and compared values are never "only a writer's". Each removal was then defended by a second, stronger model against its surviving case, in doubt kept; the lists were read
in full, and Fable signed them off. The user took the eight proposals on the open questions, except that nothing new is compared (FAT keeps STATE-002 and STATE-009; FAT STATE-003 stayed as well).

| Format | Cases before | Removed | Cases now | Rules now | Fixtures before | Fixtures now |
|---|---|---|---|---|---|---|
| ext4 | 1033 | 558 | 475 | 318 | 749 | 593 |
| FAT | 440 | 232 | 208 | 67 | 410 | 309 |
| SquashFS | 584 | 418 | 166 | 92 | 641 | 269 |
| XFS | 781 | 540 | 241 | 367 | 378 | 336 |
| LVM2 | 978 | 544 | 434 | 292 | 554 | 531 |
| UDF | 656 | 316 | 340 | 237 | 537 | 449 |
| all | 4472 | 2608 | 1864 | 1373 | 3269 | 2487 |

Cases and rules count the records that are not `retired`. Each removed case is a row of `catalog/<fs>/reduced.tsv` (ID, reason, survivor, `-` where none is needed); its record and its designs are in git history. IDs were not
renumbered (the disks are built), so a gap in a catalog is a removed case, and an ID in an entry of this file from before today may name one.

### SI-135: answers to the open questions of btrfs, exFAT and ISO 9660 before their audits (decided; each `rules.md` follows)

User, 2026-12-28: all eight proposals accepted.

1. exFAT: an access time of 0 (FatFs writes it) and labels of 12 to 15 characters (relan's tools allow them) are damage; the specification decides (SI-132 item 1).
2. exFAT: no rule for a `VolumeLength` beyond the end of the device.
3. btrfs: a volume whose leaf and node sizes differ is a damage rule; Linux decides.
4. btrfs: two cases from btrfs-convert are enough.
5. ISO 9660: the 5 cases for valid path tables stay, beside the faults of SI-132 item 5.
6. ISO 9660: all 9 zisofs cases stay, instead of the about 6 of SI-132 item 6.
7. ISO 9660: the 32 El Torito cases stay; the audit looks for overlap among them.
8. ISO 9660: forms that only old releases of a writer made are cases.

The audits start with a search for excess cases (SI-131, SI-134) and have at most three waves.

### SI-136: a format's reader does not ask whether the bytes are another format (decided; conventions section 7 item 3 follows)

User, 2026-12-28. Which format a disk holds is decided before a parser is chosen, by the magic values of each format. Whoever runs the exFAT parser on some bytes has made
that choice, and the parser takes them as they are. So no case and no rule asks a reader to notice that a volume is really another format, or was formatted over by one.
First use: a FAT32 volume formatted over an exFAT one, whose exFAT backup boot region is still there, gets no exFAT record.

### SI-137: partition tables are one target (decided)

MBR, GPT and the Apple partition map are one target, `partitions`, with one catalog, branch, pull request and set. The table is part of an ID:
`PARTITIONS-MBR-...`, `PARTITIONS-GPT-...`, `PARTITIONS-APM-...`, and `PARTITIONS-MIXED-...` for a disk with more than one.

- They are small, they give the same kind of answer (a list of partitions), and some cases belong to two tables.
- Windows dynamic disks are left out: they have no public specification, and their answer is a list of volumes. They can be a target of their own later.
- Virtual disk formats (VHD, VHDX and the others) are a target each.

### SI-138: NTFS starts with a scope on paper, and Windows is its reference (decided)

NTFS is a target. Its scope is written first, without a disk and without a machine that runs Windows: making its images is cumbersome, so what is needed has to be known before.

- Windows is the reference reader, in a virtual machine: the latest server release reads every image. QEMU's and other tools' readers are not the reference.
- Old releases of Windows write images where the latest no longer writes a form. They are writers, not judges.
- Data Deduplication is a layer on NTFS. One or two cases ask what a reader without it shows; the rest is out.

### SI-139: scope answers for partition tables (decided; its `rules.md` and the shared files follow)

User, 2026-12-29. All eleven proposals of the scope report:

1. The expected answer is a list of partitions: number, first byte, length, content hash, and type, ID, name and flags where the table has them. For the disk: the kind of table, its ID and the sector size. The extended partition is not listed.
2. A reader is told which table to read (SI-136). Another table on the disk counts only where the definition of the named one mentions it. A missing protective MBR: strict finds no GPT, lenient lists it.
3. A damaged primary GPT with a sound backup has one right answer: the partitions of the backup.
4. Overlap, an end past the disk's end, and a broken chain: strict gives an error or refuses the table, lenient lists as written, and for a broken chain what comes before the break. Bytes past the end are not compared. Silent cutting, dropping, repeating or hanging is wrong.
5. A manifest may say `sector_size`; without it the size is 512.
6. GPT is checked against the UEFI 2.11 text, which the user downloads, before its rules are frozen.
7. MBR: Microsoft's and EFI's texts decide where they speak; elsewhere two unrelated programs have to agree.
8. Chain forms that old systems wrote and Microsoft's text forbids are in, as damage: strict gives an error, lenient reads them.
9. Harmless departures in a protective MBR that programs write (size, boot flag) are valid with one right answer. Forms that no program writes are dropped.
10. The Apple map is in, small, mostly with 512-byte blocks.
11. The oldest Linux is v2.6.12. There is no checking program.

### SI-140: scope answers for NTFS (decided; its `rules.md` and the shared files follow)

User, 2026-12-29. All nine proposals of the scope report:

1. Windows NT 4.0 writes NTFS 1.2 and Windows 2000 writes 3.0 and an upgraded volume.
2. The old releases may run in QEMU. It is only the computer: Windows writes every byte, and QEMU judges nothing. The current server runs on Hyper-V.
3. The reference is Windows Server 2025 Standard without desktop, kept at one build.
4. A volume that was not closed cleanly has one right answer: its state after the log is replayed, as for ext4 and XFS. A clear refusal fails, and is told apart from wrong files.
5. Where Microsoft published nothing, what the current Windows writes is valid and what it shows is the answer, marked "observed". For 1.2 and 3.0 the listing made by the old Windows itself comes before it. When Windows contradicts a document or all other programs, the user decides.
6. A file that a reader cannot decode (encrypted, deduplicated, WOF-compressed) is listed, and reading it gives an error or a mark. Zeros or encrypted bytes given as its content are wrong.
7. Out: decryption, NTFS before 1.2, open transactions, and the rest of the report's list.
8. The programs in `tools/lab` are reused to make small images, with credit. The large images in `dataset/ntfs` are not fixtures.
9. FreeDOS and Open Watcom may be downloaded from their official sites.

### SI-141: a partition table's parser reports, and every image is read by a working system (decided)

User, 2026-12-29.

1. A parser reports what the table says; whether that makes sense is for whoever uses it. So for one bad entry in an otherwise sound table (its end before its start, a map entry without its signature): an error is right, and so is a list with the entry as written. Leaving it out silently is wrong, and so is a made-up length or content. Of such an entry only the start is compared, and the sound partitions have to be right.
2. A link of the logical chain that points outside the extended partition stays a rule. Stopping there and following it are both right; a crash, a hang or a made-up list is wrong.
3. No image is finished before a working program that is not ours has read it and returned the expected data. For a valid form that is the whole expected answer. For a damaged one, the record says what each real reader did, and at least one of the accepted answers was given by one of them. An image that no real reader confirms is not released: it goes to the user with what each reader showed.

### SI-142: the last answers on partition tables, and an expected object that may be missing (decided)

User, 2026-12-29. All three proposals on the finished set:

1. Two images stay although no working program gives their whole expected answer, documented as partly confirmed. PARTITIONS-APM-008: each entry is confirmed by some program, and no program confirms all of them. PARTITIONS-INV-APM-001: three programs refuse the map, which confirms the strict answer; the lenient one follows from SI-141 item 1 and is not confirmed. This is an exception for these two images. The rule that a working program confirms every image (SI-141 item 3) stays.
2. An expected answer can mark an object as optional: a reader may list it or not, and both are right. If it is listed, its values have to be right. In a manifest this is `{"path": "/8", "optional": true}` in `lenient` or `right` (fixture.md section 3.1). The first and only user is PARTITIONS-INV-MBR-002, the partition behind a chain link that leaves the extended partition (SI-141 item 2). Another use needs a decision of its own.
3. PARTITIONS-INV-MBR-004, PARTITIONS-INV-MBR-010, PARTITIONS-INV-APM-002, PARTITIONS-INV-APM-003 and PARTITIONS-INV-APM-004 follow the table of faults in the catalog's `rules.md` section 7: an error is right, and so is the list that the table gives.

The mark is a new optional form of a change, so the manifest's schema version stays and no other manifest changes. A program from before it does not take such a manifest silently: the schema refuses it, the code of using-the-sets.md stops with an error, and `expect.judge` asks for the object.

### SI-143: NT 4.0's volume with work left in its log is out (decided)

User, 2026-12-29. An NTFS 1.2 volume that NT 4.0 did not close, with changes only in its log, is no case and no fixture. NT 4.0 replays it; the reference, Windows Server 2025, mounts it without
a word and shows the state before those changes. Asking every reader for it would be an unreasonable demand for a system this old. Replay of the log is tested on volumes that the current Windows writes. NT 4.0's
closed volumes stay in.

### SI-144: the rule book on what a good case is (decided; applied to the rules, the sets follow)

Two rounds of asking "can this happen?" of every edited image agreed in four of five cases only. Seven reviewers (forensics, operations, library developer, filesystem author, security, archivist, suite curator)
judged the rules and voted on the same images; all of them called that question unusable. Decided by the user: every case is valid, damage with a named cause, a guard or a check
(`.claude/skills/_shared/case-rules.md`); in doubt a rule is a candidate without an image; rules that only a writer or checker uses, padding, hints and text oddities get no image; the same mistake is one case; the
answer of a broken image says what still reads and has a limit; two outside programs read each broken image. This replaces "in doubt the rule stays" and the quotas of SI-111, and one image per broken rule.
Rejected by the user: keeping a broken image only because two real readers show different content. The class stands in the name, right after the target, in three letters, and a number is used once per target and area (`FAT-GRD-CHAIN-042`; case-rules, "Names").
All names change once, together with the removal, and a list of old and new names is kept.

### SI-145: hidden objects of a UDF volume may be missing from a listing (decided)

Coordinator, 2026-12-31, on the terms of SI-142 (2). The Hidden bit of a UDF file identifier says that the existence of the object "need not be made known to the user" (ECMA-167, 4/14.4.3); UDF 2.01 (3.3.1.1.2) has UNIX
systems list it like any other. Linux leaves it out without the mount option `unhide`. So both listings are right: the object is `optional` in the expected answer, a folder together with what lies below it. A reader that
lists it has its type, values and content right. It holds for the hidden file `Non-Allocatable Space` of sparable volumes and for the hidden objects of UDF-VAL-DIR-003 and UDF-VAL-DIR-020. The cases stay: a reader that
stops at the hidden entry, or shows the hidden folder as a file, is still found out.

### SI-146: VHD and VHDX, sets whose container is the thing under test (decided)

User, 2026-12-31. Two targets, `vhd` and `vhdx`. VHD Set files, change-tracking files and full-disk encryption are out, and so is a parent name in another letter case. A pending log of a VHDX: a reader may refuse the disk with a clear message; to show the old data without a word is a failure.

Coordinator, same day; what follows from it in the shared files:

1. The files of such a set are stored as they are (`container` `none`), never converted, each with its `place`: the name that it needs when the fixture is opened.
2. The view is a list of ranges of the virtual disk, each with a hash, `zeros` or `errors`; it is what was written and no reader's answer.
3. `may_refuse` in a manifest's case is the second right answer of a disk that reads as listed: a refusal. Its text says why. It is for a log that waits and for a form that the reference reader itself does not open (split disks), not for a form that Windows reads although the text does not allow it.
4. Where the text and Windows differ, or the text is silent, the answer is what Windows and at least one other reader do, and the basis is `agreed`.
