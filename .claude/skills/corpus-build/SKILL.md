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
skills: `corpus-base-setup` and `corpus-host-setup` (the build machine, rerunnable, with a smoke test per format) and the engine's plug-in,
`.claude/skills/corpus-<catalog>/scripts/phase2.py` (section 6).
Read [../_shared/conventions.md](../_shared/conventions.md) (section 4: the allow-list), [fixture.md](../_shared/fixture.md),
[../_shared/environments.md](../_shared/environments.md), the catalog's `rules.md` sections 3 to 5 and 8, and the format's own skills
(`corpus-<fs>`; `corpus-base-setup` and `corpus-host-setup` for the build machine), which hold its scripts and what is particular to it.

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
more for that fixture by name (ext4: `ext4-4k-largedir-huge`, `ext4-4k-verity-deep-tree` and the VERITY-021
fixtures).

**The image must expose a wrong reader.** Before a design is final, name the most likely mistake of a reader for the case (it ignores
the field, takes the first copy, stops too late, reads the old version) and what that reader would return from this image. If it
returns the same as a right reader, the form is there but the case tests nothing: put the form where something reads it. A rule that
finds the form does not notice this. Examples: a remapped packet must hold a file's data, not blocks nobody opens; a fallback to a
second copy must be needed for a file, not only for an empty root; an entry for a deleted object needs the object to have existed; an
old revision is old in every structure that states it. The design's `shows` (`{case: line}`) says it for each case:
the mistake, and what differs. A case where nothing can differ says so there, and its home is an image that really has the stated form.
`build-design.sh` does not start on a new fixture without a line for each case.

**Old data under blocks that no read returns** (an unwritten extent, a preallocated block behind the end, a COW leftover) is what exposes a reader that returns
them: zeros there look right. Write a file of the same size right before the step that allocates the blocks, sync, remove it, sync. Then name the
case's file in the design's `"stale": {"<path in the view>": "<what lay there>"}`: observe reads the raw blocks, and the build is NOT CLEAN when less than half of them hold
old bytes. A hole has no block, so nothing can lie under it.

**Images of broken forms.** The same question decides here, and the edit alone often answers it with "nothing differs":
- **A copy that a reader must reject leads somewhere else.** When a break spoils one of several copies (anchor, header, table, mirror), the spoiled copy also names other valid
  data than the good one, with nothing else wrong in it. If both say the same, a reader that skips the check returns the right answer.
- **What lies behind a bound is not zero.** Fill the slack and the neighbour blocks that an overrun would read with a marker of their own, no part of any file's content. Zeros or a
  single NUL behind a name or an extent hide the overrun.
- **Spoil what the check protects, not the check.** A wrong checksum, number or version over sound content harms nobody who skips the check. In this order: a spare copy that a
  careless reader picks and that differs, while a right one falls back to the good copy; another valid block over the target, so that only its own-place field is wrong; a changed
  field that moves reads under its old checksum. A version or feature gate has no such form: it stays a plain `refuses`, marked as a gate. Where skipping the check can never do
  harm, the rule goes back to the reader test (corpus-invariants).
- **The failure comes from this break.** Name the check in the reader's source that fires, and see that no earlier check on the case's path refuses the object first. The object has the shape
  that the rule speaks of (a folder in a block of its own is not a file inside its inode).
- **One break only.** Every value that the edit makes stale (sizes, counts, totals, checksums, second copies) is recomputed, unless it is the case. What no edit can keep apart stands in the
  rule's `also_breaks`.
- **An accepted difference is needed.** Accept only a word that was observed, so that a later change of it still makes the build NOT CLEAN.
- **Linux's answer may be one of several.** Where a reader may as reasonably refuse the volume or object as read it, or read on where Linux refuses, the rule's notes say so.

**When a wrong reader proves an image.** The format's right reader makes every check that a break is about, and agrees with Linux on the stored images: names, data, sizes, labels,
errors, whether it could write. A wrong reader is the right one with one mistake that a real reader would make. Where the same fault also trips a cross-check over a whole
table that only a checking program makes, the wrong reader may lack that one too; the fixture says that a reader with the cross-check refuses. The proof counts only when:
- both agree on the unbroken base, and for a valid form on a sibling image that differs only in the case (else the reader differs everywhere and proves nothing);
- the first read that goes wrong lies in the structure that the case or rule is about, and the reader's refusal comes from its mistake, not from a check that it
  inherited from the right reader (a careless reader has no layout checks);
- they differ in what a user of the reader sees, not in internal keys or return types; empty or zeros against data or a status word is no proof;
- the sibling keeps the structure and drops only the case's value; one that lacks the structure (an empty tree, no table) agrees with every reader;
- a volume that Linux refuses though the format allows it has no wrong reader: one that returns the true files is right;
- the right side has a reference where Linux does not decide, and where other sound readers do otherwise by the specification, Linux's answer is a choice, not a proof;
- the design names the mistake first: a reader found by trying all of them until one differs proves nothing.
What a careless reader finds in the wrong place is planted in free or slack space or in a real second copy, never over sound data: that is a second fault.
Say for each image which it is: other data, too strict (it refuses what Linux reads with right data), gate, or judged. Only the first two count as proven. An independent review
samples the readers, the weakest kind first, before the number is reported.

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

### The answer comes first

Before a fixture is built, its design's case has its right answer, by the order of truth (conventions.md section 5): from what the steps will write, and for a form or a break
from the lines of the source that defines the format. An answer that differs from what the reference reader is known to do is a row of `expect.tsv` at once. After the
observation compare: `written.py <catalog> <slug>` for what was asked, the view for the rest. A difference is explained, never copied into the answer.

## 2. Build a fixture through the logger

A fixture is built freely, through the logger, with an allow-listed command set (conventions section 4), on the mounted volume and on
the unmounted image between mounts. The log is the recipe: every command runs through `fixture-log.py run` (`fixture-log.ps1` on
Windows) with `--case <ID>` on each step that aims to make a case, which becomes the entry's `cases_introduced`. A step the commands
do not show (a GUI action, work by hand, work moving to another machine) is a `note`. The build record is the one file of a fixture
that cannot be made again (fixture.md section 2); its paths are written with the placeholders (fixture.md section 11).

**File content** is generated: `$CONTENT write FILE --seed $SEED --identity <its path in the volume>`, stream 2 of the generator (fixture.md
section 4), whose lines compress about 19 times and name the file and the offset they belong to. The engine adds `--stream 2` to each command that takes a
content `--seed` (`$CONTENT`, `$FSOP fill`, `$OPS`), so a design does not say it. Where compressing would change the form (VDO's compression and
deduplication, a compressing filesystem) the design says `"content_stream": 1`. ext4 has stream 1 throughout, and an image built with stream 1 keeps it until
it is built again for another reason.
- A volume of a format without a mount is written by its device, and its identity is its name in the view: `$CONTENT write /dev/vg/lv --identity /vg/lv`.
- An identity is used once in an image. Data written over other data, or after a snapshot, gets a new one (`/vg/lv#2`): the build stops otherwise.
- Every byte of a file or LV is content, zero, other data, or undefined (`content.ranges`). observe works that out of the log's commands
  (`contents.py`: writes, truncate, fallocate, mv, ln, rm, `$FSOP`) and compares every byte; a difference is NOT CLEAN and names the file, the offset and
  the bytes found there.
- What the commands do not show (an edit of the image, stale data a case is about, a write lost in a crash) the design says for the whole file:
  `"content": {"/cases/<ID>/subject": [{"offset": 0, "length": 4096, "kind": "content", "identity": "/vg/lv"}, {"offset": 4096, "length": 512, "kind": "other",
  "what": "...", "sha256": "..."}]}` (`seed` and `stream` default to the design's; `null`: the volume has no such file). Where data was moved, `"at"` is the
  generator's offset of the range's first byte.
- Of a volume with a log to replay, `"content"` says what the file holds after the replay, for the whole file, as the view has it. Name each file that the replay changes.
- Avoid `undefined`: write or zero the range. Where that is impossible, the range says `why`.

A build is described by a design file `catalog/<catalog>/designs/<slug>.json` (`{"slug", "purpose", "configuration": {"size",
"format", "mount"}, "steps": [...]}`), and `tools/corpus/phase2/build-design.sh <slug>` runs the whole flow (WSL, as root; section 6). The format command sets every
option explicitly and pins the UUID and hash seed; size `auto` lets the build find the smallest image. A size that is no multiple of 4096 works too (vm-run.sh gives such a disk another cache mode,
and a note says so). Consecutive VM steps run in one
VM boot on the volume mounted at `$MOUNT`, host steps on the unmounted image between boots. Steps may run only the allow-list, plus
`$CONTENT` (the content generator), `$FSOP` (`tools/corpus/common/fsop.py`: fs-verity, fscrypt, many files or links in one step) and
the format's own words. A byte that is not UTF-8 is a surrogate escape in the
design (`"--vid=caf\udce9"`: the byte E9); the log keeps it in `argv_raw`. A format command that makes its image from files (`mksquashfs`) has a `"source"` list of steps on `$SRC`.
Objects keep the `cases/<ID>/subject` layout.

**Many small fixtures** (images that each hold one edit or one broken rule), where a VM boot per step would be most of the time:

- `"seed": "<word>"` in the designs: everything before a design's first host step (format, source, VM steps) comes from a base that all
  designs share whose configuration, those steps with their cases, and seed are the same. `$SEED` is the word, not the slug. The base is
  built once, and replayed once. A design's VM steps after its first host step still boot.
- `python3 tools/corpus/phase2/batch.py -- COMMAND...` runs a command, such as a script that calls `build-design.sh` for a list of slugs,
  with one VM for all observations in it; `observe.py SLUG SLUG...` does the same for built fixtures. Each image has the VM to itself while it
  is looked at, as `/dev/vda` on. A batch VM's kernel drops no line to a rate limit: a limit is the kernel's, not the volume's, so one image's lines would take from the next one's;
  `batch.py` switches them off in the VM's memory through QEMU's gdb server. An image that crashes, hangs (`$CORPUS_VM_LIMIT`, 120 seconds) or taints the kernel, or whose kernel lines come late or overflow its log, is run again alone in
  a boot of its own, and stderr says so. One that hangs there too fails with that message.
- **A batch that was stopped** (WSL went down): start it again with `build-design.sh --resume <slug>`, which passes over what it finished clean and
  builds the rest anew. A script never takes an image, a build record or a view as the sign that a fixture is finished: `finished.py <slug>` says it.
- **A design that changed after its image was built:** `finished.py --stale <fs>` names each such image and what changed, in seconds and without a VM. Run it
  before a batch counts as finished, and build what it names anew. A design's texts (purpose, `shows`, `accepted`) do not count. It compares the hash in the
  build record (`design`); for a record without one, the size, the format, the mount options and the steps with the log's commands.
- **Memory:** a python process of the tools ends with a message when it needs more than 6 GB (`$CORPUS_MEMORY_GB`; 0: no limit), so that it does not use up
  the memory of all of WSL. The programs it starts, QEMU too, have no limit from it. It comes with `fixturelib`; a script that imports neither that nor `envlib`
  (a format's own reader or editor) starts with `import memlimit` (`tools/corpus/common`).
- `"alone": true` in a design: its observations never share a VM (a view that takes longer than the limit, a format whose driver keeps
  something between mounts).

**The build flow** (fixture.md section 5):

1. Build through the logger (`new-fixture.py`, then the engine's `build.py`). The finished image is written into the image store
   as a dynamic VHDX without the logger: storing it is not a build step, and the log ends with the last step that changes the image.
2. Tally the image (`tally.py fixture <slug>`) and confirm every case of the log's `cases_introduced` is held in the tally
   (`tally.py aimed <slug>`). When one is not, build again, up to three builds, but not after two that miss the same cases; then a `note` in the build record names what is still
   missing, that case is left for a gap fixture, and `build-design.sh` finishes the fixture but exits 1 (`NOT CLEAN`).
3. Record the view, the dump, the tally, the manifest and the readme's facts: `regen-fixture.py <catalog> <slug>`, which runs the
   engine's `observe.py` (section 3). A case whose rule holds on some other object and not on its own (`/cases/<ID>/subject`, or what
   the tally part's `own_paths` names; without either it says `not checked`)
   (`tally.py elsewhere <slug>`) makes the build `NOT CLEAN`: the design did not make the form where it meant to. When that is right, a
   line `elsewhere <ID> <reason>` (tab-separated) in `catalog/<catalog>/rule-ok.tsv` accepts it.
   A wrong checksum on any object (`tally.py checksums <slug>`) makes it `NOT CLEAN` too, unless an introduced case held on that same
   object is about one (the tally part's `CHECKSUM_CASES`, or a line `checksum <ID> <reason>` in `rule-ok.tsv`), or the design accepts it
   (`"accepted"`): an edit that leaves the checksum stale shows the reader a wrong checksum, not the case. A format whose tally part
   names no `WRONG_CHECKSUMS` says `not checked`.
   Before the first host step that names a case (`"case"`; a step without one is not looked at), `build.py` tallies the disk (seconds for an ordinary image) and fails when the case's rule
   holds already: such a rule cannot show that the edit worked. Fix the rule, or accept it there as `held-before <ID> <reason>`.
4. Replay the log on a fresh image (`replay.py <slug>`): the rebuild must tally the same cases, else the build fails with the
   differing IDs. This shows the log is complete.
5. Every process validates each file it wrote once, at its end; `lint-fixture.py` on the fixture reports nothing but the readme's
   purpose (`fill-left`), else `build-design.sh` exits 1.

   observe also writes the manifest's `expect` (fixture.md section 3.1) from the design's `shows`, the case rule or the edit, the view and the catalog's proof
   tables, and prints `expect: not derived: ...` for what they do not say. Answer each line before the fixture counts as finished: a missing `shows` line in
   the design, another right answer (a valid form that Linux refuses or fails on, a reader's choice) in `catalog/<catalog>/expect.tsv`. Do not edit the block.

Then a person (or the build worker) writes the readme's purpose under the generated paragraphs. Of a volume that a right reader refuses, the second one
(`**Refused**`) says that this is right and why; the purpose does not repeat it. A rule that looks wrong is
reported, not worked around; the rules in `catalog/<catalog>/case-rules.tsv` are changed by the orchestrator, followed by `tally.py
rematch --all --fs <catalog>`.

Run each build in a clean environment and pin what can be pinned: UUID, hash seed, the format time, and the build VM's CPU count
(one CPU: block placement depends on the CPU a writer runs on). Two runs are not byte-identical (driver times, inode generations):
the stored image is the artefact and the build log its provenance. Pitfalls: sync before unmount (delayed allocation); push a
threshold well past its limit, since another configuration moves it; nothing mounts the image read-write after the build; an older
driver's image is hashed and copied before any newer driver sees it.

**States.** Reach unclean states by official means first: `dm-log-writes`, `dm-flakey`, a VM hard kill, the format's shutdown
control, the format tools' journal-writing commands, a Windows VM power-off or the cut-off copy in `tools/lab`; for the Linux
filesystems also a debugger break at the cut point a writer trace names, in the build VM (`vm-run.sh --gdb`, environments.md), or
a patched kernel build. Editing bytes is for `reader-only` cases and invariant breaks only.

**Multi-file fixtures.** A fixture of several files (a VHDX chain, an ext4 filesystem with an external journal device, an LVM volume
group) lists each in the manifest with its role (a design's `"devices"`, section 6); the tally walks each file whose role the catalog's tally reads (`TALLY_ROLES` in `tally_<catalog>.py`).

**Encrypted content.** A fixture with encrypted directories is observed without keys (the kernel's no-key names). A separate
`<slug>-unlocked` fixture shares its image by name, carries the keys file and is observed with the keys loaded: `unlock-fixture.py
<catalog> <slug>` starts it, a person writes the readme's purpose, and `regen-fixture.py` writes the rest. A case path is the name the
driver shows; where the dump tools show a different name, the view's path for the same object is used. When the original is
rebuilt, `new-fixture.py --rebuild` names its unlocked fixture: start that one again and regenerate it, since the image hash changes.

## 3. Observe

`tools/corpus/phase2/observe.py` (run by `regen-fixture.py`; a format whose driver is not in the build VM has its own
`scripts/observe.py`) works on copies, hashing each image
before and after. The view, the reader run and the checker run each use a copy of their own (fixture.md section 7). It writes:

- the view `<slug>.view.jsonl` from the origin driver, loaded read-only (fixture.md section 4), with every value the driver reports
  for each entry and the volume, not only what today's cases need (rules-template section 8). There is one: where the volume has a log to replay, it is read after the origin's own
  recovery on a copy (the plug-in's `replayed_options`). `tools/corpus/phase2/view.py <slug>...` writes the view alone again;
- the dump `<slug>.dump.txt`, the origin's own debug tool output, raw;
- the tally `<slug>.tally.json` (`tally.py`): every value the dump tools expose, as facts, parsed by the format's tally part only,
  and the cases the fixture holds;
- **the second oracle:** every value both the view and the tally's facts report (sizes, link counts, flags, extents, xattr names) is
  compared object by object number, and a difference goes in `disagreements`; it is investigated, never settled by picking one. A
  dump that contradicts its own raw value goes in `dump_self_inconsistent` with its cause, and the raw value is compared;
- the reader word (the open step and a read of each aimed subject, with the case's `reader_parameters` and `lookup` vectors) and the
  checker word from one repair run on a copy (`rules.md` section 3), by the tests of record-format section 7;
- the observation work file and the manifest, the index with the image hashes (fixture.md section 3).

When a word of a packed fixture is not `reads-as-valid` or the kernel log has a problem line, observe reads each case again in a boot of
its own, on a fresh copy, so the reader word is the case's own. The checker's run stays fixture-wide: a checker word that differs from
Phase 1's is diagnosed on an isolated scratch fixture (never committed) before anything is concluded, and that fixture's words go in the case's `isolated` entry.

The reader run reads everything in a case's folder, whatever its name: data ranges, link targets, folders, xattrs. It goes on after an error; one error
makes the word `error-on-access`. An object that is only there to compare with, or that the build needed, goes in the design:
`"context": {"<case>": {"<name in its folder>": "<reason>"}}`; it is read too, after all else, and its errors and kernel lines are not in
the word. A folder whose list returns the same entries again is `hangs`. One with more than 4,000,000 entries (the design's `"folder_limit": <N>`: another
number) is `error-on-access`, and `NOT CLEAN` until the design's `"accepted"` says why, since that limit is ours. An object that the view shows and the reader run did not read makes the build `NOT CLEAN`. A case that takes more than 60 seconds stops
observe with its name (`$CORPUS_CASE_LIMIT`: another number of seconds). A checker or dump tool that runs for more than 10 minutes (the design's `"tool_limit": <seconds>`: another
limit) is stopped, and its word is `abort`. What a design accepts (`"accepted"`) stays visible: it is in the
observation's `disagreements` with the reason.

When the driver refuses the reader run's read-write open, observe tries once more with `ro`: if that works, or the volume comes up
read-only by itself, the word is `read-only-only`, and only read-only after the access is `goes-read-only`
(also ext4's `emergency_ro`, which leaves the mount's flag alone). A volume the driver shuts down while it is read is `error-on-access`. A case's own worse word
stands; `also` in the observation keeps the other word, as it does a warning on the read-only open. `--unexpected` names every case whose
reader or checker word is none of those that the record states (`unobserved` states nothing; an invariant's `not-detected` is `reads-as-valid` or `no-change`), and
the refused open's kernel lines unless a case of the volume expects such a refusal. A design that mounts `ro` and a format with
`READ_ONLY`, `NO_MOUNT` or `READER_OPTIONS = ("ro",)` are not asked for a read-write open.

A volume the driver refuses, also read-only, stops observe, unless the design says `"refuses": true` or the `expected` of one of its cases says it
(`refuses`): a wrong kernel or option looks the same. Where the command or the
kernel log says that this environment cannot open such a volume (an unknown option, a compressor the kernel lacks), it always stops:
fix the environment. A broken volume can make the driver give such a text itself (`Cannot allocate memory` for a block far behind the end). Its design
then names the text, `"refusal": "<text>"`, and how many of its last steps are the break, `"break_steps": <N>`: observe builds the volume without them,
and believes the refusal, read-write or read-only and also in a mount of the plug-in's checker, only when the same VM opens that volume right after. Kernel lines of a real shortage
of memory (the OOM killer, an allocation failure) stop observe all the same. `"break_steps"` alone is for a break whose record says
`not-detected` on a volume that opens read-only: observe reads the volume without the break too, and accepts `read-only-only` when both give it. `"refuses"` expects every kernel problem line when the driver refuses the whole volume. When it refuses only a part
(one LVM pool among sound ones), a line passes only when the plug-in's `line_case(line, cases)` says it is about a refused case, or the
design accepts it (`"accepted"`); any other makes the build `NOT CLEAN`.

When the kernel does not come back from the open or from an access, or crashes there, observe goes on, and the word is `hangs` or `crashes` (record-format
section 7). A hang is two runs, each alone in its boot, without a sign of life at the same place: half of `$CORPUS_VM_LIMIT` (120 seconds)
long, then twice that limit with a quiet console. Two runs that stop at different places are a slow host, and stop observe. The build is clean only when the catalog's record expects the word
(`unobserved` is not enough). A case is a valid form: its design must also accept the word (`"accepted"`), with the reason why Linux may not be
followed. When the catalog expects such a word, the fixture's boots are its own, as with `"alone": true`. A plug-in with a view or
reads of its own calls `vm.step("access", <view path>, <operation>)` before each access (or reads through `vm.access`), and `vm.skipped(path, operation)` to leave one out: without them the
place is only the case, and a view that hangs is empty.

## 4. Regenerate and rematch

Every file of a fixture except the build log is derived from the image and the log:

- **Rules changed** (`case-rules.tsv`): `tally.py rematch --all --fs <catalog>` rewrites every tally's `cases` from its stored facts in seconds,
  without images, VM or dump tools; proofs and variants are kept. Lint reports a tally whose cases differ from what the current rules
  give (`rules-changed`).
- **A derived file's format or the facts changed** (a schema, the view, the tally part's parser): `regen-fixture.py <catalog>
  <slug>...` writes the tally, the view, the dump, the manifest, the keys file and the readme's facts again and validates them once.
- **A proof, a `shows` line, a case rule or `expect.tsv` changed**: `expect.py images/<catalog>` writes the `expect` blocks again, without images or a VM; then
  `regen-fixture.py --readme-only` for refused volumes. `expect.py --check` finds blocks that are behind their sources.
- **The build record's format changed**: `migrate-build-log.py images/<catalog>` rewrites the build records, losslessly (each entry,
  with its placeholders put back, equals the old one); a record whose log does not say its old configuration is refused.

## 5. Verification of the set

`checklist.py build --fs <catalog>` and `checklist.py report --fs <catalog>` write the checklist and `catalog/<catalog>/coverage.md`: forms contained against forms
listed, by kind, origin, scope and area, and the uncovered forms, those with a rule first. Those are the next gap fixtures.
`verify-manifest.py images/<catalog>/*.manifest.json --images <store>/<catalog>` is how anyone checks a fixture set (size first, then
SHA-256). `lint-fixture.py images/<catalog>` reports 0 problems.

## 6. The engine and a format's plug-in

`tools/corpus/phase2/` holds the scripts every format shares: `prepare.py`, `build.py`, `observe.py`, `vmjob.py` (inside the VM),
`batch.py` and `vmbatch.py` (one VM for many images), `envlib.py` and `build-design.sh`; `tools/corpus/common/replay.py` uses them too. The format is the slug's first part. What a format
does differently is in `formats.py`'s class `Format`, whose attributes and methods are the hooks, each documented there with its
default. **To add a format:**

1. Its setup skill supplies `/opt/corpus/env-<catalog>.tsv`: a `linux` row (`linux`, version, tarball SHA-256, kernel folder; the VM
   boots `/opt/corpus/kernels/linux-<name>` by the folder's name) and one row per tool package (name, version, the folder that holds
   its `sbin/` or `bin/`), plus `<package>@<version>` and `linux@<version>` rows for older writers and other kernels. The packages in
   the plug-in's `PACKAGES` are first on `PATH`, on the host and in the VM; no other row but `linux` is required. The kernel needs the driver built in, with 9p and virtio.
2. `.claude/skills/corpus-<catalog>/scripts/phase2.py`: a subclass of `formats.Format`, then `FORMAT = <Class>()`. `PACKAGES`,
   `KERNEL_PROBLEMS` (which lines of the kernel log are the driver's problems; below), `dump_commands` (or `dump`) and `oracle` are required; `check` gives the checker's verdict from `rules.md` section 3; the rest only
   where the default is wrong. ext4's is the model; `tools/corpus/phase2/tests/test_e2e.py` holds three small ones. It is loaded on the
   host and in the VM.
3. `tools/corpus/common/tally_<catalog>.py`: the tally part (`facts`, `VOCABULARY`, `VOLUME_PREFIXES`, `facts_md`). It runs its tools
   with `fixturelib.tool_env(<catalog>)`. For a fixture of several disks: `TALLY_ROLES` names the roles whose disks are walked, each
   with facts of its own (default only `image`); `SIBLING_FACTS = True` gives `facts(disk, others)` the other disks too,
   `[(raw disk, role)]`, for a volume whose facts need them all; `SIBLING_ROLES` is only for disks a step makes that the design's
   `"devices"` do not list, in order.
4. The base fixture through `build-design.sh`.

**`KERNEL_PROBLEMS`** is a regex, and a plug-in without it does not load. A line it matches makes every word of that boot
`warn-continue` and fails a build, so match what the driver says about the volume's bytes being wrong or about an error it met:
corruption, a failed check, a read or write error, a forced shutdown, a feature it turned off. Do not match a notice that comes with a
sound volume: a deprecated format or option, "was not properly unmounted", a log replay, the mounted line. The engine adds the kernel's
own lines for every format (`WARNING:`, `BUG:`, `Call Trace`, `I/O error, dev`, `attempt to access beyond end of device`) and looks
only at lines after the job started, not at the boot's.

What a format needs, and the hook or design key for it:

| Need | Use |
|---|---|
| Other mount type or options | `MOUNT_TYPE`; `view_options` (the view: read-only, no log replay, the log device still named); `READER_OPTIONS`; a design's `"mount_type"` |
| A driver that only reads | `READ_ONLY = True` (or a design's `"read_only": true`, logged as `mount: -o ro`): no boot in the build; objects come from `"source"`. A read-only mount is then no `goes-read-only`. `READER_OPTIONS = ("ro",)` only for a driver that refuses a mount without it |
| The first size tried | `START_SIZE`, for size `auto`: at least the format tool's minimum (XFS: 300 MiB) |
| An image made from files | a design's `"source"` steps on `$SRC`, `"size": "none"`, `"format": ["mksquashfs", "$SRC", "$IMG", ...]`; the `/cases/<ID>/subject` layout is made in `$SRC` |
| Several disks | a design's `"devices": [{"role", "size", "format"}]`: `<slug>-img1`, ... are `$IMG1`, ... on the host and `$DEV1`, ... (`/dev/vdb`, ...) in the VM. `vmjob.py` puts the kernel's devtmpfs on `/dev`, so every disk, loop device and device-mapper volume has its node. A role is the manifest's: `log`, `journal`, `parent`, `extent`, `descriptor`, or the format's own word (`pv`, `realtime`; lowercase letters, digits, hyphens; not `image`). The build logs them in a `devices:` note, where the tally and the manifest read them. At most 128 disks in a VM; more than 8 run alone, outside a batch |
| A device left out (a degraded volume) | `"missing": true` on a device of `"devices"`, the last ones of the list (the image is never one). It is made and written with the others at the build and replay; the observation does not attach, tally or store it, and the manifest lists it in `missing_devices`. The plug-in reads `self.missing` (the `<n>` left out) in `view_options`, `replayed_options` and `reader_options` (the reader run's options), to add `degraded` and drop a mount option that names such a disk; `dump`, `check` and `other_readers` get the disks that are there |
| No mount (a volume manager) | `NO_MOUNT = True`, `open_commands` and `close_commands`, and the format's own `view`, `read_case` and `case_lines`; no `"format"` when the steps make the volume; settings such as `LVM_SYSTEM_DIR` in `VM_ENV` |
| No file tree and no mount (partition tables) | `NO_MOUNT = True` and the format's own `view`, `read_case` and `case_lines`; `inside(commands, fx)` gives the listing of what is inside (path, `start`, `length`, `type`, scoped keys), which `written.py` compares with the view (`INSIDE_IS_ALL = False` when the view may have more objects) |
| Generated bytes at offsets of a disk | `DISK_WRITES = True`: a host step `$CONTENT write $IMG<N> --ranges OFF:LEN,... --seed $SEED --identity /@disk<N>` (`/@disk` for the image; inside the disk, which it does not grow), or the same from a VM step on `$DEV<N>`. An entry of `inside` with a `start` and `length` has the content of those bytes (`"content": None`: none to compare) |
| Disks with 4096-byte sectors | a design's `"configuration": {"sector_size": 4096}`: the VM's drives and the loop devices get it (not the 2.6 kernels), the build notes it, the manifest says `sector_size`; the plug-in's tally reads `fixturelib.SECTOR`, and its hooks in the VM read the drive's own size. A tool that works on the image file takes its own option |
| Words on the kernel command line (`gpt`) | a design's `"configuration": {"kernel_words": "gpt"}`: every boot of the fixture takes them (`vm-run.sh --append`), not of the 2.6 kernels |
| A checker, dump or repair that needs the driver | `IN_VM = ("check", "dump", "other_readers")`, any of them: the same hook runs in the VM on the disks' devices, opens the volume itself (`el.open_volume([], logged=False)`), and may repair the copy |
| Programs that are not in `PACKAGES` (a second reader, a quota tool) | an environment row for each and its name in `TOOL_ROWS` (a row whose program formats a disk is a dependency of the build record; the others are not). Every program of a step, the dump, the checker, `open_commands` and `other_readers` comes from `PACKAGES` or these rows; a distribution's own does not run, whatever `PATH` finds. A command a hook starts itself (`subprocess`) names it through `el.tool(...)` or `vm.tool(...)` |
| A volume this kernel cannot open | `CANNOT_RUN`: the regex of what the driver logs then (SquashFS: `compression\. This is not supported`), so it is no `refuses` |
| Old data under a file's unwritten blocks (`"stale"`) on another disk, or without FIEMAP in the view | `unread_blocks(line, facts)`: `[(disk number, byte offset, length)]`. The default reads the view's `<fs>:fiemap` (`fiemap` in `ENTRY_VALUES`) on the image |
| Content that every byte is checked against | `CONTENT_STREAM = 2`. `scripts/ops.py` takes `--stream` beside `--seed` and passes it to `content.stream`. `content_steps(argv)` says what the format's own commands do to files or volumes (`contents.py` lists the operations: `write`, `zero`, `byte`, `size`, `copy` for a snapshot, `clone`, `remove`, ...). A `view` hook of its own hashes with `vm.content_of(node, size, vm.undefined(path, size))` and adds `**vm.ranges_of(path, node, size)` to the line's `content` |
| Programs in steps | `STEP_TOOLS` (VM), `HOST_TOOLS` (unmounted disks; `$SRC` names the source tree: `mcopy -i $IMG $SRC/f ::`, a second `mksquashfs`), `step_argv` and `host_argv` for a word of its own; ioctls in the format's `scripts/ops.py`, run as `$OPS` |
| An older writer | a design's `"writers": {"<package>": "<version>"}`: its programs format the image and run in host and VM steps, by full path in the log; `writer_env` gives its settings. The view, dump and checker stay the pinned ones |
| Values in the view | `ENTRY_VALUES`, `entry_values`, `volume_values`, with their `REGISTRY` texts; `vm.text_raw(bytes)` for text that may not be UTF-8 (fixture.md section 4) |
| A checker run in several steps | `check` returns every run and one state |
| No checking program (`rules.md` section 3: `none`) | no `check` in the plug-in: the base gives None, the cases get no `checker` word, and the build finishes clean |
| A checker run that does not read every case's form (LVM: a RAID superblock no tool reads; several layers with a state each) | `case_state(case, checked)` returns the case's own state out of what `check` returned, which may carry keys of its own (`"states": {"<layer>": "<state>"}`, from the VM too), or None where no run read what makes the case. The case then has `"unchecked": true` and no `checker` word, and compare fails it when the catalog expects one. `state` stays the worst of every run, also of a layer no case is in: a case worse than it stops observe, and the observation keeps it as `checker_state` when a case's differs |
| An oracle difference, a dump that contradicts itself, or a kernel line that is right for this fixture | Without a word about it the build ends NOT CLEAN and names it. A kernel line is expected in the own boot of a case of which the catalog expects a reader word other than `reads-as-valid`, and in the boots of the whole volume when that own boot shows the same line, or `line_case` says it is about that case; or everywhere when the design says `"kernel_warnings_expected": true`. Anything else goes in the design with its reason: `"accepted": [{"text": "<part of the named line>", "reason": "..."}]`; leave the kernel's time stamp out of `text` |
| Objects without a file name (LVM segments) | the tally part gives each a path of its own, such as `/<volume>/<segment number>`: two objects with one path stop the tally, as a tally keys them by path |
| Objects that are no files (LVM volumes) | the tally part (`tally_<catalog>.py`) has `own_paths(id, objects)`: the paths of the objects a build made for the case, by which the tally points a case at its own object (`tally.py rematch --all` after adding it) and `tally.py elsewhere`, `rule-check.py` and the look before an edit tell them from others; and `view_path(path)` when the view shows an object under another path than the tally (a volume's second segment), for lint's `case-at` |
| Structures with checksums | the tally part names `WRONG_CHECKSUMS`, rule texts that hold where one is wrong (`"lvm:tsb.formatted & !lvm:tsb.csum_ok"`, `"udf:inode.tag_problems~crc"`, a volume's list `"xfs:crc.bad"`, one structure per entry), or `()` for a format without checksums; `CHECKSUM_CASES`, the IDs of the cases about a wrong one; and, when a volume's list names objects, `checksum_path(entry, objects)`: the path of the entry's object, or None. A structure without an object is explained only by a case whose rule names that fact |
| Rules that hold without their form | `python tools/corpus/common/rule-check.py <catalog>` after the rules or the fixtures change: the cases held where they should not be, an OR without a `partial` note, each form of an OR that no image holds (`unbuilt`: build it, or accept it), equal rules, cases without one. `plain_volumes` names the format commands of volumes nobody edited, and `--make-plain` (WSL) tries the edit cases' rules on them; `--plain FILE...` takes facts files, tallies or images. Accepted findings go in `rule-ok.tsv` with a reason |
| Inode numbers that mean nothing on the disk (FAT: a counter of the mount) | `OBJECT_NUMBERS = False`: the view has no `object`, and the dump's `numbers` are empty |
| A driver that changes names (FAT as `msdos`: 8 characters, lower case) | `case_folder(case, mtype)` gives the folder's name under `/cases` for each ID, different for every case of a fixture. Designs still write `/cases/<ID>`; the engine puts the name into the steps and finds the case by it. A build whose driver keeps another name than the plug-in says fails |
| What the checker's repair may lose | `case_lines(lines, case, folder)`: the view lines compared before and after the repair, by default those under the case's folder, else the folder. A view of its own names them here. A case with no line before or after the repair (a state of the volume) is judged by the whole view, without what is under the other cases' folders; observe fails when there is nothing to compare. When the driver refused the volume before the repair, the whole repaired volume is compared with the volume before the edits that end the build log. `EDIT_TOOLS`, a regex of program names, says which host programs are edits (default: `poke.py` and `*edit.py`) |
| A `view` hook of its own | each line needs `path` (from `/`) and `type`; give `size`, `object` (what the dump's `numbers` are) and `category` (`ordinary` or `driver-created`) where they mean something. A key no entry has is left out; one that only some entries have is null in the others (lint: `key-left-out`). The volume record needs `label` and `uuid` (null where there is none); the engine adds `format` and `bytes`. Every other key is `<catalog>:<name>` with a `REGISTRY` row |
| A case that is a state of the volume | its steps still make `/cases/<ID>` without a `subject`; observe fails on a case the build made no folder for, unless the plug-in says `CASE_FOLDERS = False`: then its reader word is the mount's own |
| A volume the driver recovers on opening it (a dirty log) | `replayed_options(facts, mount)`: the options that let it (XFS `["ro"]`, with `logdev=` when the log is another disk), or None when the volume's facts show nothing to replay. The fixture's view is then read with them, and the checker word compares with it; the view of the volume as it lies (`view_options`) stays inside observe. `REPLAY_LINES`, a regex of what the driver logs when it replays (XFS: `Starting recovery`), makes a replay nobody named stop observe: in the boot of `view_options` always, in the reader's when `replayed_options` gave None. Off by default |
| Steps on another kernel | `"kernel": "<version>"` on the steps (a `linux@<version>` row). On a 2.6 kernel each step is one operation of the old-vm.sh job (corpus-host-setup, "Kernel steps on a 2.6 kernel"): `{"kernel": "2.6.12", "case": [...], "argv": ["fill", "$MOUNT/cases/<ID>/subject", "5000", "a"]}`; `mount`, `umount` and the crash steps `poweroff`, `shutdown`, `shutdown-logflush` as everywhere. No `$CONTENT`, no other program, no blank in a word: such a step stops the build. The engine opens and closes the volume, and logs and replays each operation. With `"writers": {"linux": "2.6.12"}` the boot that makes `/cases` runs there too; configuration `"one_boot": true` makes `/cases` in the boot of the first VM steps instead, for a driver that cannot use the volume at a second mount |
| A fact of the volume beside the reader word (UDF: the word is `warn-continue`, and the volume opens read-only only) | `OBSERVED_VOLUME = ("udf:write_allowed",)`: these keys of the view's volume record, and no others, are in the observation too, under `volume`. A key the record lacks stops observe; when the driver refused the volume it is null. Without the attribute the observation has no `volume` |
| Values of the volume record that a repair changes by nature (counts, a record of errors, whether a log was replayed). Any other that differs after the repair, a label, a volume ID, a mount option, makes the word `fix-discards-data` | `VOLUME_RECOUNTED = ("xfs:counts", "xfs:geometry.flags:quota", ...)`: a key, a part of an object, or one item of a list in it. A path that neither the volume record nor `REGISTRY` knows stops observe, so name such a flag in its key's row; the free counts of statfs are left out for every format |
| Names that the damaged image holds in a folder the driver refuses, so that a repair that shows them again loses nothing | `dump_paths(text)`: the view paths that the dump lists (FAT: `mdir`). Any other new name there is a loss, for it may be the remains of a lost one |
| Proof tables of its own, or a table of differences from Linux | a class in `tools/corpus/common/expect.py` (`ADAPTERS`): `proof()` gives True or the reason word; `of_disk()` gives rows as `expect.tsv` has them from the format's own reading of the stored image |
| A second reader | `other_readers`: its runs are kept in the observation, ungraded |
| A disc that holds more than its view shows (boot entries, several trees, sessions) | `boot_lines(el, img)`: the view's boot lines, which the engine writes after the first line, so `view` returns entries alone; `disc_fields(el, img, options)`: the manifest's `tree`, `trees` and `session_start` (fixture.md sections 3 and 4) |

## Existing triggers and proofs

`catalog/<catalog>/triggers/<CASE-ID>.sh` and `proofs/<CASE-ID>.sh` exist for fixtures built per case. They are data of the fixtures
they built: the observe script runs a fixture's proofs where its build had them, and `compare.py` and `prove.py` judge only those
fixtures (fixture.md section 7). No new per-case trigger or proof script is written.

## Workers

You are the orchestrator (conventions section 0). You do not build images or read dumps yourself.

| Unit | Worker writes | When |
|---|---|---|
| Environment | the format's tools and smoke test in `corpus-host-setup`; the engine's plug-in (`phase2.py`, section 6) in `corpus-<catalog>`; `rules.md` section 8 (the registry of the view's scoped keys); the format's tally part (`tally_<catalog>.py` with its `VOCABULARY`); the base fixture, end to end | once per format, first |
| Plan | the fixture plan: base, topic and volume-wide fixtures, each case's home by the placement rule | once, and again after the coverage report shows gaps |
| Fixture | one fixture through the build flow (section 2): its design or steps, the build, the readme's purpose | one worker per fixture, in parallel, up to what the build hosts take; no more than ten fixtures until the check "Before the bulk is built" below has passed |
| Diagnosis | why a case aimed at a fixture is not held: a fixed step, or the case left for a gap fixture with the reason | one worker per failing case |

**The Environment unit builds the base fixture end to end.** For a new format the first fixture is where the plug-in,
the tally part and the view schema are written, so it is one unit, not a split across workers: it builds the pinned
environment (environments.md), writes the plug-in, writes the registry of `rules.md` section 8 (every value the driver exposes, each
with its source; rules-template section 8, "Record more values rather than fewer"), and builds the base fixture. What it
writes is what every later unit runs. The user reviews its report (conventions section 0, "A format's first fixture") and ratifies the registry.

For NTFS and ReFS, `tools/lab` already has generators and an orchestrator. Extend them; do not build a second mechanism beside them.

**Before the bulk is built**, on the first ten or so fixtures, valid and broken: hold every design against its record's `build` by script
(format command, options, edits, values) and settle each departure, since a volume with one byte changed is not the form that the record
builds; compare the plug-in's own reader (the one without a mistake) with the view that the reference reader gives; and let one reviewer who
built none of them read a sample (once, on Opus or Fable; not a review round of the catalog; conventions section 0, "Reviewing ends"). What these find late means building again.

## Done means

Every case is held in a fixture (its tally) or is in `not-covered.md` with its reason (could not build, needs hardware or a size we
cannot produce); `lint-fixture.py images/<catalog>` reports 0 problems; `verify-manifest.py` is clean; `expect.py --check` finds nothing, and each line it cannot derive is read; `written.py` has no unexplained `differs`, `unfollowed` or `failed`; the checklist and the coverage
report are current. A person reviews `not-covered.md`.

Publishing ends Phase 2: `publish.py <catalog> --store DIR... --out DIR` compresses the files and writes each manifest's `published`
(commit the manifests), then `publish.py <catalog> --store DIR... --out DIR --upload` creates the releases and uploads the assets
(fixture.md section 1, "Releases"). The upload publishes: a person runs it, or a worker only with their explicit approval.

## Report

Fixtures built (base, topic, volume-wide, gap), cases held in a fixture out of cases in the catalog (`checklist.py report`), the
not-covered list, oracle disagreements and how each was resolved, and what each fixture worker learned that was not in the catalog.
Then rewrite State, Known gaps and For the next phase in `catalog/<catalog>/README.md` (conventions section 1).
