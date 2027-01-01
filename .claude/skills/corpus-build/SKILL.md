---
name: corpus-build
description: Steps 6 (build) and 7 (proof) of the disk format conformance corpus - turn the records of a format into images and prove each image with readers that are not ours. Use this when asked to plan, design, build or rebuild test images or fixtures for a format; to decide which image a case belongs in; to make a dirty journal, a crash state, damage or a guard; to write a format's engine plug-in; to observe, tally or replay a fixture; to prove an image by a working system or two outside readers, with time and memory; to regenerate fixtures after a rule or format change; or when cases have no image yet.
---

# Build and proof: steps 6 and 7
What a case is, its class and what counts as proof: [case-rules.md](../_shared/case-rules.md). Nothing is built for a candidate or a record without a class.
- **Input:** `catalog/<catalog>/` after step 5: `cases.jsonl`, `causes.md`, `rules.md` (sections 3 to 5 and 8).
- **Output:** `tally-rules.tsv`: once `tally_<fs>.py` gives facts, one unit per group of areas writes a rule for each case from its record and `facts.md` (fixture.md, "Tally rules"), `-`
  where the dumps cannot show the form. Fixtures in `images/<catalog>/`, images in the image store, `checklist.tsv`, `coverage.md`, `facts.md`, `readers.tsv`, and once per format its tools and plug-in.
- **Read:** [fixture.md](../_shared/fixture.md) (files, names, manifest, limits), [environments.md](../_shared/environments.md) (which machine runs what),
  [record-format.md](../_shared/record-format.md) sections 3 to 7, the skill `corpus-<catalog>`, and for the build machine `corpus-host-setup` and `corpus-base-setup`.

Building changes no record: what an image shows against one goes back to step 5 as a fix unit, with the evidence. A tally rule that looks wrong is reported, not worked around: the
orchestrator changes it, then runs `tally.py rematch --all --fs <catalog>`.

## 1. Plan the images
### Where a case goes
- **A broken case** (`DMG`, `GRD`, `CHK`) has an image of its own with the case's name. Its base is the smallest valid image that has the structure.
- **The base image** is made with the format tool's defaults; only label, UUID and hash seed are fixed. A valid case that the defaults can hold belongs there.
- **Topic images** (`<fs>-val-<topic>`) are for an option, state or combination that the defaults cannot hold. A new form goes on an unpublished one where it disturbs nothing. Such
  an image changes only what its topic needs and aims only at cases the base cannot hold, so that a failure points at the topic. Cases it holds besides are fine.
- **One image per state of the whole volume** (a dirty journal, orphans, a recorded error, MMP), and **gap images** for forms that `coverage.md` lists as uncovered.

The plan is a file of the catalog that names cases by ID only (`fixture-plan.tsv`). `pack.py` keeps cases with conflicting settings apart. A case whose values need another setting
to be valid pairs them in its `variants` (an inode size with a block size at least as large).

**Size.** A few MB as a rule, more only when space runs out. Any apparent size is fine, but sparse throughout: sparse work images on a filesystem that keeps holes (WSL's ext4; XFS
for a disk above 16 TiB), sparse copies, never a full-size write. Above about 1 GiB of real data stop and report, unless the user accepted more for that fixture by name; a very
large volume that would pass it is captured with the format's metadata tool (`e2image`, `xfs_metadump`, `btrfs-image`), and its readme says that file contents do not apply.

**A configuration that cannot be built.** Before you drop it, find where the limit lives, with a source line. Our environment (kernel config, tool version, size): fix it; 64 KiB
ext4 blocks only need `TRANSPARENT_HUGEPAGE` in the VM's kernel. The writer alone, while a real reader accepts the state: a patched writer is in scope. The reference reader, and no
real reader accepts it: out of scope. Build no big tooling for a state that no real system meets; in doubt, ask the user. What stays unbuilt is a candidate (`cannot-build`).
### The answer comes first
Before a build, the design's case has its right answer, by the order of truth (conventions section 5): from what the steps will write, and for a form or a break from the lines of
the source that defines the format. Where the reference reader is known to differ, that is a row of `expect.tsv` at once. After the observation, compare: `written.py <catalog>
<slug>` for what was asked, the view for the rest. A difference is explained, never copied into the answer.
### The image must expose a wrong reader
Take the record's `mistake` and work out what that reader returns from this image. If it is what a right reader returns, the form is there but tests nothing: put it where something
reads it. A remapped packet holds a file's data, not blocks that nobody opens; a fallback to a second copy is needed for a file, not for an empty root; an entry of a deleted object
needs the object to have existed; an old revision is old in every structure that states it. The tally notices none of this. The design's `shows` (`{case: line}`) says for each case
what the mistake is and what differs, or that nothing can; `build-design.sh` starts no new fixture without it.

**Old data under blocks that no read returns** (an unwritten extent, a preallocated block behind the end, a copy-on-write leftover) exposes a reader that returns them; zeros there
look right. Write a file of the same size right before the step that allocates the blocks, sync, remove it, sync. Name the case's file in the design's `"stale": {"<path in the
view>": "<what lay there>"}`: observe reads the raw blocks, and the build is NOT CLEAN when less than half hold old bytes. A hole has no block, so nothing can lie under it.

- **A copy that must be rejected leads somewhere else.** When one of several copies (anchor, header, table, mirror) is spoiled, it also names other valid data than the good one,
  with nothing else wrong in it. If both say the same, a reader that skips the check returns the right answer.
- **What lies behind a bound is not zero.** Fill the slack and the neighbour blocks that an overrun would read with a marker that is in no file; zeros or a NUL hide the overrun.
- **Spoil what a check protects, not the check.** A wrong checksum over sound content harms nobody who skips the check; only a `CHK` image has it. Else use a spare copy that
  differs and that a careless reader picks, or another valid block over the target, so that only its own-place field is wrong. Where a skipped check does no harm, back to step 4.
- **The failure comes from this break.** Name the check in the reader's source that fires, and see that no earlier one on the path refuses the object first. The object has the
  shape the case speaks of: a folder in a block of its own is not a folder inside its inode.
- **One break.** In a guard or a check, every other value that the edit makes stale (sizes, counts, checksums, second copies) is made right; what cannot be kept apart stands in the
  record's `notes`. Damage keeps what its cause leaves. What a careless reader finds in the wrong place is planted in free space or a real second copy, never over sound data.

## 2. Build a fixture through the logger
`tools/corpus/phase2/build-design.sh <slug>` (WSL, as root) builds, tallies, observes, replays and lints one fixture from its design, `catalog/<catalog>/designs/<slug>.json`:
`{"slug", "purpose", "configuration": {"size", "format", "mount"}, "steps": [...], "shows"}`. It ends clean or says `NOT CLEAN` and why.
- **The log is the recipe.** Every command runs through `fixture-log.py run` (`fixture-log.ps1` on Windows), with `--case <ID>` on a step that aims to make a case; a GUI action,
  handwork or a change of machine is a `note`. The build record is the one file of a fixture that cannot be made again.
- **Allowed commands** are `formats.STEP_TOOLS` and the plug-in's, `$CONTENT` (the content generator), `$FSOP` (`fsop.py`: fs-verity, fscrypt, many files or links in one step) and
  `$OPS` (the format's own), so that a log can later become a writer's calls. `mount` and `umount` only of the fixture's device at `$MOUNT`. VM steps run on the volume at
  `$MOUNT`, consecutive ones in one boot; host steps run on the unmounted image between boots. The objects of a case are under `/cases/<ID>/`, the one it is about is `subject`.
- **The format command** sets every option explicitly and pins UUID and hash seed. Size `auto` finds the smallest image. A size that is no multiple of 4096 works too. **A byte that
  is not UTF-8** is a surrogate escape in the design (`"caf\udce9"` is the byte E9); the log keeps it in `argv_raw`.
- **Repeatable as far as it goes.** Run in a clean environment; pin UUID, seed, format time and the VM's CPU count (one: block placement depends on the CPU of the writer). Driver
  times and inode generations still differ, so the stored image is the artefact and the log its provenance.
- **Traps.** Sync before unmount (delayed allocation). Push a threshold well past its limit, since another configuration moves it. Nothing mounts the image read-write after the
  build. An older driver's image is hashed and copied before a newer driver sees it. A scratch image of an earlier attempt is not used again.
### File content
`$CONTENT write FILE --seed $SEED --identity <its path in the volume>` writes lines that name their file and offset and compress well (stream 2, added by the engine).
- Where compression would change the form (VDO, a compressing filesystem) the design says `"content_stream": 1`. ext4 has stream 1; no image is rebuilt for that alone.
- A volume without a mount is written by its device; its identity is its name in the view: `$CONTENT write /dev/vg/lv --identity /vg/lv`.
- An identity is used once in an image. Data over other data, or after a snapshot, gets a new one (`/vg/lv#2`), else the build stops.
- Observe works out from the log which bytes are content, zero, other data or undefined (`contents.py`) and compares every one; a difference is NOT CLEAN and names file, offset and
  bytes. What the commands do not show (an edit, stale data, a write lost in a crash) the design states for the whole file: `"content": {"<path>": [{"offset", "length", "kind":
  "content", "identity"}, {"offset", "length", "kind": "other", "what", "sha256"}]}`; `"at"` is the generator's offset of moved data, `null` a file the volume does not have.
- Of a volume with a log to replay, `"content"` says in full what each file that the replay changes holds afterwards. Avoid `undefined`: write or zero the range, else say `why`.
### States, damage and starting from a finished disk
- **Unclean states come from official means first:** `dm-log-writes`, `dm-flakey`, a hard kill of the VM, the format's shutdown control, its tools' journal-writing commands, a
  Windows VM's power-off or the cut-off copy in `tools/lab`, a debugger break at a cut point from a writer trace (`vm-run.sh --gdb`), a patched kernel. Bytes are edited where the
  record's first route is a `field-edit`; the edit is a host step (`poke.py` or the format's edit tool).
- **A design can start from a finished disk** (`fromstore.py`, fixture.md section 5): `"closed"` imports an image that a closed writer (a Windows machine) made once; it is never
  built again, and replay checks its hash. `"base_fixture": "<slug>"` starts from the stored images of an observed fixture, with host steps only: the cheap way to a broken image.
- **For NTFS and ReFS,** extend the generators and the orchestrator of `tools/lab`; build no second mechanism. **Encrypted folders** are observed without keys. `unlock-fixture.py
  <catalog> <slug>` starts `<slug>-unlocked`, which shares the image and has the keys (fixture.md section 9). After a rebuild of the original, start and regenerate it again.
### Many small images
- `"seed": "<word>"`: designs with the same configuration, seed and steps before the first host step share one base, built and replayed once. `$SEED` is the word, not the slug.
- `batch.py -- COMMAND...` runs a command, such as a script that builds a list of slugs, with one VM for all its observations; `observe.py SLUG SLUG...` does so for built fixtures.
  Each image has the VM to itself while it is looked at. The kernel's rate limit for log lines is switched off there, since one image's lines would take from the next one's. An
  image that crashes, hangs or taints the kernel, or whose lines come late or overflow the log, runs again alone, and stderr says so. `"alone": true` keeps a design out of shared
  VMs: a view that takes longer than the limit, or a driver that keeps something between mounts.
- **A batch that was stopped** (WSL went down) goes on with `build-design.sh --resume <slug>`. No file of a fixture is a sign that it is finished; `finished.py <slug>` says it.
  Before a batch counts as finished, `finished.py --stale <fs>` names in seconds each image whose design changed since (texts such as `shows` do not count). Build those again.
- **Memory.** A Python tool stops above 6 GB (`$CORPUS_MEMORY_GB`), to spare WSL; QEMU has no such limit. A script without `fixturelib` or `envlib` starts with `import memlimit`.
### What makes a build NOT CLEAN
What a person accepts for a tally rule is a line of `rule-ok.tsv` (`check id reason`, tab-separated); what is right for one fixture is in its design, `"accepted": [{"text": "<part
of the named line>", "reason"}]`, without the kernel's time stamp. Accept only what was observed, so that a later change shows again; it stays visible in the observation.
1. **Held before the edit:** the tally rule holds before the first host step that names the case, so it cannot show that the edit worked. Fix the rule, or accept `held-before`.
2. **Not held** (`tally.py aimed`): the build is repeated, up to three times, but not after two that miss the same cases. The case is then left for a gap image, and a note says so.
3. **Held elsewhere** (`tally.py elsewhere`): on another object and not on the case's own, so the form is not where the design meant it. Accept `elsewhere` when that is right.
4. **A wrong checksum** (`tally.py checksums`) that no case on that object is about: the reader then meets the checksum, not the case.
5. **The observation** shows a word, a kernel line or a difference that nobody expected (section 3), or **the replay** (`replay.py`) tallies other cases: the log is incomplete.
6. **Lint** reports more than the readme's missing purpose. A person or the builder writes that last; it does not repeat the generated `**Refused**` paragraph.

`not checked` means that the tally part lacks what a check needs (section 6). `expect: not derived: ...` names what the manifest's `expect` lacks: answer each line before the
fixture is finished, with a `shows` line or a row of `expect.tsv`, never in the block itself.

## 3. Observe
`observe.py`, run by `regen-fixture.py`, works on copies and hashes the image before and after. A format whose driver is not in the build VM has its own `scripts/observe.py`. View,
reader run and checker run each have a copy of their own. It writes:
- **the view:** everything the origin driver reports, loaded read-only, not only what today's cases need. Where a log waits for replay, it is read after the driver's own recovery
  (`replayed_options`). `view.py <slug>` writes the view alone again;
- **the dump** of the origin's debug tool, raw, and **the tally**: every value the dump tools expose, parsed by the format's tally part only, and the cases held. With them come the
  reader's and the checker's words (record-format section 7) and the manifest with its `expect`;
- **the second oracle:** each value that view and tally both report is compared, and a difference is in `disagreements`. It is investigated, never settled by picking one. A dump
  that contradicts its own raw value goes to `dump_self_inconsistent` with the cause, and the raw value is compared.

**The reader run** reads everything in a case's folder: data, link targets, folders, attributes. It goes on after an error; one makes the word `error-on-access`.
- What only serves to compare is the design's `"context": {"<case>": {"<name>": "<reason>"}}`: read last, not in the word. What the view shows and the run missed fails.
- In a shared image, one bad word or kernel line makes observe read every case again in a boot of its own; those words count.
- A folder that lists the same entries again is `hangs`. More than 4,000,000 entries are `error-on-access` and need `accepted`, since that limit is ours (`"folder_limit"`).
- A read-write open that is refused is tried again with `ro`: `read-only-only` when that works or the volume comes up read-only by itself; `goes-read-only` only when it turns so
  after the access. A volume that the driver shuts down while it is read is `error-on-access`. A case's own worse word stands, and `also` keeps the other.
- A word that the record's answer does not explain is NOT CLEAN until the design accepts it; `observe.py --unexpected <slug>` lists them.

**A volume that the driver refuses** stops observe, since a wrong kernel or option looks the same, unless the record's `result` is `refuses` or the design says `"refuses": true`.
- Where the log says that this environment cannot open it (an unknown option, a compressor the kernel lacks), it always stops: fix the environment.
- A broken volume can itself bring such a text (`Cannot allocate memory` for a block far behind the end). The design then has `"refusal": "<text>"` and `"break_steps": <N>`, how
  many of its last steps are the break: observe believes it only when the same VM opens the volume without them right after, and never beside a real memory shortage.
- `"break_steps"` alone is for a break that reads as valid on a volume that opens read-only anyway: the word passes when the volume without the break gives the same. When only a
  part is refused (one LVM pool), a kernel line passes only when `line_case` ties it to a refused case.

## 4. Proof
No image is finished before readers that are not ours have read it, else we may test against answers that we made up. Our own readers and the program under test never count. An
image that no outside reader confirms is not released: it goes to the user with what each reader showed.

**A valid image** is proven when a working system (an operating system or its own driver, not a parser of ours) read it and gave the whole expected data.
- For a format whose driver is in the pinned kernel, the build VM is that system: every byte agrees with the content rules, `written.py` has no unexplained `differs`, `unfollowed`
  or `failed`, and the view agrees with the answer worked out before the build.
- Where that reader refuses the form, reads it otherwise or shows less than the case is about, another system or release that supports it has to give the answer: an older kernel,
  Windows through `tools/lab`, the format's original system. An outside tool or library helps to settle the answer (`agreed`), but is no system.

**A broken image** is read by two outside programs, best of different origin: a tool that shares the driver's library makes the same mistake twice. One is enough where it is the format's original program (case-rules.md) and gives exactly the recorded answer.
- At least one lists or reads files. The other may be a checker that says what it found in the damaged structure; an exit code or an unrelated complaint is not enough.
- Let each list the whole volume and read every file, not only open it, so that the run also shows `still_reads`. Give each a fresh copy, for a checker or a mount may repair.
- The driver in the VM and the format's checker run anyway. Another program is an environment row in `TOOL_ROWS` and a command in the plug-in's `other_readers`; its output is kept
  in the observation, ungraded. One that runs elsewhere is run by its own script, with version and output kept the same way.
- They may differ from each other and from our answer; each result is recorded as it is. When none gave an answer that the record accepts, look at the edit and the answer again.

**Time and memory.** A right reader ends within the limit: the record's `limit`, else the default of fixture.md section 3. Measure each reader of a broken image:
- a program: the time from start to exit, and the peak resident memory of the process and its children. A driver in the VM: the time from the open to the end of the last read, and
  the largest fall of `MemAvailable` from just before the open (file cache does not count there). Starting the machine and unpacking do not count;
- the tools' own stopping times (below) are longer than a case's limit. A run that ends in between is no hang: it is recorded with its seconds and has missed the limit, as has one
  that took more memory. A miss is a finding about that reader; when every sound reader misses the limit, the limit or the image is wrong.

**A hang or a crash is a result,** recorded with the limit it ran into, and the next reader goes on with a fresh copy.
- In the VM a hang is two runs, each alone in a boot, without a sign of life at the same place: first for half of `$CORPUS_VM_LIMIT` (120 seconds), then for twice that limit with a
  quiet console. Two runs that stop at different places are a slow host and stop observe. The observation's `stuck` says where, in which kernel functions, and for how long.
- One case has 60 seconds (`$CORPUS_CASE_LIMIT`), else observe stops with its name. A checker (then `abort`), dump tool or outside reader has 10 minutes (`"tool_limit"`). Run an
  outside program that did not end once more, alone, before you record `hangs`.
- The design accepts the word with a reason: for a guard, that this reader has the mistake; for a valid form, why Linux is not to be followed. Such fixtures boot alone.
- A plug-in with reads of its own calls `vm.step("access", <view path>, <operation>)` before each access (or reads through `vm.access`), and `vm.skipped(path, operation)` to leave
  one out. Without them the place is only the case, and a view that hangs is empty.

**The table.** `readers-table.py <fs>` makes `catalog/<fs>/readers.tsv` from the observations: per case and image each reader, its version, origin and role, its result, what it
showed, seconds and memory. Never edit it; run the reader again. Lint asks of it what case-rules D asks. **A result that contradicts the record** goes back to step 5 with the
observation: the disk is not what was asked for, the answer was wrong, or the reader is. Only in the last case the record stays, and `expect.tsv` corrects the listing.
### When a wrong reader proves an image
This shows that the image tests something; it does not replace the proof above. The format's right reader makes every check that a break is about and agrees with Linux on the
stored images: names, data, sizes, labels, errors, whether it could write. A wrong reader is the right one with the record's `mistake`. It may also lack a cross-check that only a
checking program makes; the fixture then says so. The proof counts only when:
- the mistake was named first (a reader found by trying all until one differs proves nothing), and both agree on the unbroken base, and for a valid form on a sibling image that
  differs only in the case. The sibling keeps the structure: one without it agrees with every reader;
- the first read that goes wrong lies in the structure the case is about, and a refusal comes from the mistake, not from an inherited check (a careless reader has none);
- they differ in what a user sees, not in internal keys or return types; empty or zeros against data or a status word is no proof;
- the right side has a reference where Linux does not decide. Where other sound readers do otherwise by the specification, Linux's answer is a choice, not a proof. A volume that
  Linux refuses though the format allows it has no wrong reader: one that returns the true files is right.

Say for each image which it is: other data, too strict (it refuses what Linux reads with right data), gate, or judged. Only the first two count as `proven` in the manifest
(fixture.md section 3.1). Somebody who wrote none of the readers samples them, the weakest kind first, before the number is reported.

## 5. Regenerate and check the set
Every file of a fixture but the build log comes from the image and the log. After a change of
- tally rules: `tally.py rematch --all --fs <catalog>` (seconds, from the stored facts), then `rule-check.py <catalog>`, which finds rules that hold without their form, forms of an
  OR that no image holds (`unbuilt`) and equal rules; `--make-plain` (WSL) tries the edit cases' rules on volumes that nobody edited;
- a schema, the view or the tally part's parser: `regen-fixture.py <catalog> <slug>...`; a proof, `shows`, `expect.tsv`: `expect.py images/<catalog>`, then `--readme-only`; the
  build record's format: `migrate-build-log.py images/<catalog>`, which loses nothing.
- **Older ext4 fixtures** were built per case with `triggers/<ID>.sh` (and `<ID>.post.sh`, a host step) and `proofs/<ID>.sh`. No new ones are written. Observe runs such a proof on
  `subject` (exit 0) and `control` (exit 1; for a case of the volume, the repaired copy). `compare.py` judges only these.

**A case without an image:** one that cannot be built goes back to the candidates (`cannot-build`, with what is missing); one that is merely not built yet has a row `image` in
`gaps.tsv`.

**Steps 6 and 7 are done when** every case has its image by the tally (`checklist.py build`, then `report`, with `--fs <catalog>`; the read and write marks are filled by
corpus-consume); every image is proven by outside readers (section 4) and `readers.tsv` is current; every case with a `mistake` is told apart, or the manifest says why not (section 4); `finished.py --stale`, `lint-fixture.py images/<catalog>`, `verify-manifest.py images/<catalog>/*.manifest.json
--images <store>/<catalog>` and `expect.py --check` find nothing, and each line it cannot derive was read. Report the images by kind, the cases without one and why, how
disagreements were settled, and which readers hung or missed the limit. Publishing (fixture.md section 1) needs a person's explicit approval.

## 6. The engine and a format's plug-in
`tools/corpus/phase2/` is shared by all formats (`vmjob.py` runs inside the VM). The format is the slug's first part; what it does differently is in its plug-in, a subclass of
`Format` in `formats.py`, where each hook is described with its default. Read that file before you write one. **To add a format:**
1. Its setup supplies `/opt/corpus/env-<catalog>.tsv`: a `linux` row (version, tarball SHA-256, kernel folder), a row per tool package (name, version, the folder with its `sbin/`
   or `bin/`), and `<package>@<version>` and `linux@<version>` rows for older ones. The VM boots `/opt/corpus/kernels/linux-<name>`, with the driver, 9p and virtio built in.
2. `.claude/skills/corpus-<catalog>/scripts/phase2.py` ends with `FORMAT = <Class>()`. `PACKAGES` (first on `PATH`), `KERNEL_PROBLEMS`, `dump_commands` (or `dump`) and `oracle` are
   required, `check` gives the checker's verdict (`rules.md` section 3), the rest only where the default is wrong. ext4's is the model; `phase2/tests/test_e2e.py` has small ones.
3. `tools/corpus/common/tally_<catalog>.py`, the tally part: `facts`, `VOCABULARY`, `VOLUME_PREFIXES`, `facts_md`; tools run with `fixturelib.tool_env`. Then build the base image.

**`KERNEL_PROBLEMS`** is a regex. A line it matches makes every word of that boot `warn-continue` and fails a build. Match what the driver says about wrong bytes or an error it
met: corruption, a failed check, a read or write error, a forced shutdown, a feature it turned off. Do not match what comes with a sound volume: a deprecated option, "was not
properly unmounted", a log replay, the mounted line. The engine adds the kernel's own lines (`WARNING:`, `BUG:`, `Call Trace`, I/O errors), from the job's start on.
### Mounting and disks
- **Mount type or options:** `MOUNT_TYPE` or a design's `"mount_type"`; `view_options` (read-only, no log replay, the log device still named); `READER_OPTIONS`, `("ro",)` only for
  a driver that refuses a mount without it. `START_SIZE`, the first size of `auto`, is at least the format tool's minimum (XFS: 300 MiB).
- **A driver that only reads:** `READ_ONLY = True` or a design's `"read_only": true`: no boot in the build. **An image made from files:** a design's `"source"` steps on `$SRC`,
  where they make `/cases/<ID>/subject`, `"size": "none"` and `"format": ["mksquashfs", "$SRC", "$IMG", ...]`.
- **Several disks:** `"devices": [{"role", "size", "format"}]` are `$IMG1`, ... on the host and `$DEV1`, ... in the VM. A role is one of the manifest's or the format's own word,
  not `image`. At most 128 disks in a VM; more than 8 run outside a batch. In the tally part, `TALLY_ROLES` names the roles that are walked, `SIBLING_FACTS = True` gives `facts`
  the other disks too, and `SIBLING_ROLES` is only for disks that a step makes and `"devices"` lacks.
- **A device left out** (a degraded volume): `"missing": true` on the last devices. It is built with the others, but not attached, tallied or stored. The plug-in reads
  `self.missing` in its options hooks, to add `degraded` and to drop an option that names the disk.
- **No mount** (a volume manager): `NO_MOUNT = True`, `open_commands`, `close_commands`, own `view`, `read_case` and `case_lines`; settings such as `LVM_SYSTEM_DIR` in `VM_ENV`.
  Without a file tree (partition tables), `inside(commands, fx)` gives the listing that `written.py` compares (`INSIDE_IS_ALL = False` when the view may have more).
- **Bytes at offsets of a disk:** `DISK_WRITES = True`, then `$CONTENT write $IMG<N> --ranges OFF:LEN,... --seed $SEED --identity /@disk<N>` (`/@disk` for the image).
- **4096-byte sectors:** configuration `"sector_size": 4096`. The tally part reads `fixturelib.SECTOR`, hooks in the VM the drive's own size; a tool on the image file needs its own
  option. **Kernel command line:** configuration `"kernel_words": "gpt"`. Neither works on 2.6 kernels.
- **A log that the driver replays on opening:** `replayed_options(facts, mount)` gives the options that let it, or None; view and checker word then go by the recovered volume.
  `REPLAY_LINES`, a regex of what the driver logs, makes a replay that nobody named stop observe. `CANNOT_RUN`, a regex too, names a volume this kernel cannot open.
### Programs and older writers
- **Programs in steps:** `STEP_TOOLS` (VM), `HOST_TOOLS` (unmounted disks), `step_argv` and `host_argv` for a word of its own, ioctls in `scripts/ops.py` as `$OPS`; `fusemount.py`
  for a write through a FUSE driver, `loopdev.py` for a tool that takes only a block device.
- **Every program comes from `PACKAGES` or `TOOL_ROWS`,** with an environment row; a distribution's own does not run. A hook names one by `el.tool(...)` or `vm.tool(...)`.
- **A checker, dump or reader that needs the driver:** `IN_VM` names the hooks that run in the VM; they open the volume themselves (`el.open_volume([], logged=False)`).
- **An older writer:** `"writers": {"<package>": "<version>"}` formats the image and runs in the steps; `writer_env` gives its settings. View, dump and checker stay pinned.
- **Another kernel:** `"kernel": "<version>"` on the steps. On a 2.6 kernel each step is one operation of the old-vm.sh job (corpus-host-setup, "Kernel steps on a 2.6 kernel"): no
  `$CONTENT`, no other program, no blank in a word. With `"writers": {"linux": "2.6.12"}` the boot that makes `/cases` runs there too; configuration `"one_boot": true` makes
  `/cases` in the first steps' boot, for a driver that cannot use the volume at a second mount.
### View and tally
- **Values:** `ENTRY_VALUES`, `entry_values`, `volume_values`, each key with its `REGISTRY` text; `vm.text_raw(bytes)` for text that may not be UTF-8. `OBSERVED_VOLUME` names
  volume keys that the observation keeps beside the word (UDF: the volume opens read-only only).
- **A `view` hook of its own:** each line has `path` and `type`, and `size`, `object`, `category` where they mean something. A key that no entry has is left out; one that some have
  is null in the others (`key-left-out`). The volume record needs `label` and `uuid`, or null. Other keys are `<catalog>:<name>`. `boot_lines`, `disc_fields`: discs.
- **Checked content:** `CONTENT_STREAM = 2`. `ops.py` takes `--stream` beside `--seed`; `content_steps(argv)` says what the format's commands do to files. An own `view` hashes with
  `vm.content_of(node, size, vm.undefined(path, size))` and adds `**vm.ranges_of(path, node, size)`. `unread_blocks(line, facts)`: `"stale"` on another disk or without FIEMAP.
- **Names and numbers that are not the disk's** (FAT): `OBJECT_NUMBERS = False` where inode numbers count within the mount; `case_folder(case, mtype)` where the driver changes
  names (designs keep `/cases/<ID>`). **A case that is a state of the volume** still makes `/cases/<ID>`, without `subject`, unless `CASE_FOLDERS = False`.
- **Objects without a file name** (LVM segments): the tally part gives each a path of its own; two with one path stop the tally. `own_paths(id, objects)` names the objects made for
  a case, for `elsewhere`, `rule-check.py` and the look before an edit; `view_path(path)` gives an object's other name in the view.
- **Checksums:** the tally part names `WRONG_CHECKSUMS`, rule texts that hold where one is wrong, one per structure, or `()` for a format without; `checksum_path(entry, objects)`
  when a list of the volume names the objects. The cases about one come from the records (`check` of kind `checksum`, or a route with `leave-stale`) and from `rule-ok.tsv`
  (`checksum`).
### Checker and other readers
- **`check`** returns every run and one state; without it there is no checker word, and the build is clean. Where the runs do not read every form, `case_state(case, checked)` gives
  a case's own state, or None (`"unchecked": true`); no case may be worse than the whole run.
- **What a repair may lose** is judged on `case_lines`, by default the view lines under the case's folder; a case without any goes by the whole view. When the driver refused the
  volume before the repair, the repaired one is compared with the volume before the edits that end the log; `EDIT_TOOLS` says which programs are edits.
- **No loss:** volume values that a repair changes by nature (counts, a record of errors), named in `VOLUME_RECOUNTED`; any other that differs, such as a label, is a loss. Names
  shown again in a folder the driver refused, when `dump_paths(text)` finds them in the damaged image's dump.
- **Outside readers:** `other_readers`, with three optional names where the defaults do not do: `READERS` (a program's package, origin and role), `IDLE_LINES` (a checker's lines
  that say no finding) and `reader_result` (the word of a run).
- **`readers-table.py`** names a program by its package (two programs of one package are one witness, and a run that did not read stands), and writes `not-detected` for a sound
  answer on a broken image whose record asks for more, as for a checker's `no-change` on any broken image.
- **Tables of wrong readers or of differences from Linux: a class in `expect.py` (`ADAPTERS`). **A kernel line that is right** is expected in
  the boot of a case whose record expects an error, everywhere with `"kernel_warnings_expected": true` in the design, and else `accepted`.

## 7. Workers and cost
The orchestrator (conventions section 0) builds no image and reads no dump. Its units:
- **Environment**, once per format, first, by one worker, since its parts depend on each other: tools and smoke test, plug-in, tally part, the registry of view keys (`rules.md`
  section 8) and the base image. The user reviews the first image and the registry. Record more values rather than fewer: a missing one means observing all again.
- **Plan:** which image each case goes to, and the designs, by script where cases are alike; again when `coverage.md` shows gaps.
- **Fixture:** one image through section 2 and its readme's purpose, in parallel, as the build host allows. **Diagnosis:** why an aimed case is not held.

**Before the bulk,** on the first ten or so images, valid and broken: hold every design against its record's `build` by script (format command, options, edits, values), since a
volume with one byte changed is not the form of the record; compare the format's right reader with the reference reader's view; and let one reviewer who built none of them read a
sample, once, on Opus or Fable. No more images are built until this has passed.

**Cost.** Most of a builder's tokens go into reading its own growing context again at each step, not into building disks. So use short-lived workers, one per image or per small
batch of like designs, never one builder for a whole format.
- Give each a packet with its records and designs. Text that all share comes first, byte for byte the same, the image's own part last; start one worker and wait for its first
  answer before the rest, so that they find the shared part in the cache.
- Make fixed steps a script and run several per command. An image takes minutes: no open research in a brief, and test suites run once, at the end.
