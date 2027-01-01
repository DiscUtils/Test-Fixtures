# The design unit: steps for planned XFS images

You write the design (`catalog/xfs/designs/<slug>.json`) of the images your brief names, and try it until it is clean. A person reviews it and
builds the real image from it. The brief holds the cases: the record, the rule the tally must find, the notes.

Read in your first turn: the brief; `.claude/skills/corpus-xfs/SKILL.md` ("Building a fixture", "Editing bytes", "The checker"); the two finished
designs the brief names. The head of `scripts/xfs_edit.py` has the edit language, the head of `scripts/ops.py` the raw operations.

**A wrong image that looks right is the worst result.** When a case cannot be made as its record says, leave it out and say why. Never
bend the steps, or choose a subject, so that the rule holds and the scenario does not.

## What you may touch

- Write only the design files your brief names, and your unit folder. Never the rules, records, plan, scripts, other designs or `images/`.
  A rule, record or tool that looks wrong: say so in `out.md`, with the evidence.
- The only program that builds is `python .claude/skills/corpus-xfs/scripts/try-design.py <slug>`, from the repository root (a minute or two; it
  works on a copy, and two run at a time). This lifts "do not run the machine's tools" from corpus-unit for that program alone: start no `wsl`, VM, mkfs
  or loop device yourself.
- A refused action stays refused: go on without it and name it.
- No agents, no web, no downloads, no window. Nothing you start outlives you.

## The design

- `slug`, `purpose` (one or two sentences: what the image shows), `configuration` (start from the brief's; change only what the plan row asks), `steps`.
- **One step is one command**: `{"case": ["XFS-..."], "argv": [...]}` on the mounted volume, or with `"where": "host"` on the unmounted image. No shell: no
  pipes, globs, loops or `$(...)`. Many like steps: write a small generator in your `tmp/` and have it write the file. Each step starts a
  program and is logged, so for hundreds of like changes use one that takes a count: `$FSOP fill`, `$OPS attr-set … --count N`, `$OPS punch-half`.
- Words: `$MOUNT`, `$DEV`, `$SEED`, `$IMG` (`$EDIT` gets the image by itself, as last argument). Programs: mkdir mv rm rmdir ln truncate setfattr chattr
  setfacl touch chown chmod mknod mkfifo fallocate sync mount umount sleep, xfs_io xfs_quota xfs_growfs xfs_freeze xfs_spaceman xfs_rtcp, `$CONTENT`,
  `$FSOP`, `$OPS`; host: `$EDIT`, xfs_db xfs_admin.
- Every case has a folder `$MOUNT/cases/<ID>` with its subject in it, but a case whose form is on a metadata inode: name that one only in the first `mkdir`'s
  `case` list. **Each case has a subject of its own**: an edit for one case must not
  change another's file. A case about the volume has a plain file `subject` in its folder.
- File data always comes from `$CONTENT write PATH --seed $SEED --identity /cases/<ID>/<name> --ranges OFFSET:LENGTH,...` (or `--size N`): the
  content is then known. Never `xfs_io pwrite` for data that stays. Small files: a few blocks, unless the case is about size.
  It compresses, so large data and files of hundreds of extents are `$CONTENT` too, but no larger than the case needs: a stored disk stays under
  5 MiB at zstd -8. An identity is used once: a second version of the bytes (written over the first, or after a snapshot) has `...#2`.
- Every byte of every file is worked out from the steps and compared (corpus-xfs `phase2.py` io_steps knows `xfs_io`'s commands; one that it does not
  know stops the build: say so in your output). When an edit of the image, or a crash, leaves other bytes than the steps say, the design gives them
  itself: `"content": {"<path>": [{"offset", "length", "kind", ...}]}` (corpus `_shared/fixture.md` section 4, `content.ranges`). First be sure that
  the form explains the difference: it may be the mistake that the comparison is there to find.
- **The image must expose a wrong reader** (corpus-build section 1): the case rule only finds the form. For each case the design has a line in
  `"shows": {"<case>": "<the reader's most likely mistake>: <what it returns then, and what is right>"}`; for a plain read (a reader that does not know
  the form fails or gives wrong bytes) `"plain read: ..."` with what fails. Think of a reader that ignores the field, takes the first copy, stops too
  early, or reads the old version. When it returns the same as a right reader, change the design: put the form where a file's data, name, size or
  attribute depends on it. Examples: a tree of two levels has files on its last leaf; a shared extent differs from its copy after a write; a log that
  is replayed changes a name or bytes that the view shows; stale blocks hold another file's old bytes; an unwritten extent lies on blocks that held
  data before; a deleted object existed; a limit is reached by an object that is read. When nothing a reader returns can differ (a counter, a hint), the
  line says so: `"nothing differs: ..."`, and names what a checker or a writer would get wrong.
- **Prove the line where a reader for it exists**: `python .claude/skills/corpus-xfs/scripts/wrong-readers.py --list` names them (unwritten flag ignored, first leaf only,
  log not replayed, ...). Begin the line with the name: `"[unwritten] ignores the unwritten flag: ..."`; the try reads the image with that mistake and is NOT CLEAN when the case's
  folder comes out right. Then the line is false or the case is too weak: change the steps, or say `nothing differs`. A line without a name is only your judgement.
- **A dirty log must change something the view shows** (bytes, a size, a name, a mode). When it changes the bytes of a file, say what the file holds afterwards, for
  the whole file: `"content": {"<path>": [{"offset": 0, "length": 16384, "kind": "zero"}, {"offset": 16384, "length": 8192, "kind": "content",
  "identity": "<path>", "at": 0}]}`, or null when the file is gone. `xfs-val-4k-log-append-maps` is an example.
- **Old data under a block** (an unwritten extent, a block behind the end of the file, a zeroed realtime extent, a COW leftover): right before the step that
  allocates it write a file `old` of the same size in the case's folder, `sync -f`, `rm` it, `sync -f`. Then name the case's file in
  `"stale": {"<path>": "<what lay there>"}`: each try and each final build reads the raw blocks and is NOT CLEAN when they hold zeros. A hole has no
  block, so nothing can be under it.
- `NOT CLEAN` with "reader word of ID: X, and the catalog expects Y" (or "checker word"): first check that the design makes the case's form and that
  nothing else in the case's folder or on the volume causes the word. When it is the form itself, leave the design as it is and give the line in your
  output: the record may be wrong. Never bend a design until the words match, and never write `"accepted"` for a word.
- Every object in a case's folder is read and counts for its word. What is there only to compare with or to build the case goes into
  `"context": {"<case>": {"<name in its folder>": "<reason>"}}`, never the subject itself.
- What a real writer left stays as it is, also when the kernel of today refuses the volume for it: `"refuses": true` in the design.
- The view lists every name. A form that needs thousands of names or links (a high link count) is made by an edit of the count when the scenario is about
  what a reader does with the number.
- `case` lists the cases a step is for. Several cases may share one step only when it does the same for all (the `mkdir`).
- Fragmented files: write every other block (`--ranges 0:4096,8192:4096,...`), or `$FSOP` (its head lists what it does); a forced order on
  the disk needs `sync` or `xfs_io -c fsync` between writes.
- An edit is made with `$EDIT ... --crc recompute`. `--crc stale` only when the case is about a wrong checksum.
- Refer to things by path (`inode:/cases/XFS-VAL-X-001/subject`), never by an inode, block or record number you saw in one build.
  The reverse map record of a file is `rec:rmapbt:AG:/PATH`; an edit of an extent needs the same change there, else the driver shuts the volume down.
- A build that runs out of space starts again with twice the size, which changes the geometry: look at `sb.dblocks`, `sb.rgcount` in the facts when the case
  is about it. A log or group size that the 1 GiB reference volume cannot hold needs `"exact_size": true` beside `size`.
- Keep it small: as few files and blocks as the form needs. `try-design.py` prints the stored size: 14 MB is an empty volume with its log, above 30 MB look for a way
  with less data. (A tree of many levels needs fewer extents when a 245-byte attribute, set before the data, leaves its root in the inode less room.)

- **What xfs_repair repairs, and what it passes, are never in one image**: it gives one verdict for the volume, so a form it says nothing about would be recorded
  as repaired. Put the cases it has a line about in a second design, `<slug>-fixed.json`, with the same configuration (another label and UUID), and
  keep those it passes in `<slug>.json`. A case whose repair takes away a name, an inode or data (`fix-discards-data`) needs an image of its own: say so in `out.md`. `try-design.py` says `look:` when this may be so; the lines are in `checker_run` of `observation.json`.
- One argument holds at most 128 KiB. A long log intent: `"times"` and `"join"` in `$EDIT log-append` (its head).

## Trying

`try-design.py <slug>` prints the problems, then one line per case, then `clean` or `NOT CLEAN`. In `.corpus-work/xfs/tries/<slug>/` are `build.log`,
`facts.json` (what the tally sees), `observation.json` and the view. `try-design.py --facts <slug> /cases/<ID>` prints the facts of the objects under a
path, `--facts <slug>` alone those of the volume. Wanted:

- no `look:` line that you have not answered in `out.md`.
- no `misses a case`: the rule holds on the case's own subject. When it does not, look at its facts and compare with the rule.
- no `is somewhere else`: the form lies only in the folder of its own case.
- `nobody expects` names lines of the kernel, of the checker or a difference between readers. Find the cause. When it is a fault of the
  steps, mend them. When the record's expectation differs from what the driver or `xfs_repair` does, change nothing: write it in `out.md`.
- An edited volume has `xfs_repair` say something about the edited object and nothing about another one. Counts that an edit must keep right
  (used bytes, extent counts, tree records) are part of the edit.

Then read each scenario sentence again beside the facts: **the rule is often weaker than the scenario.** When a sentence asks for several
forms (`variants`), make each one that this image can hold, as its own subject (`subject-a`, `subject-b`); those for another image are in the plan row
(`forms`, `needs`).

At most 12 tries per image. After that, take out the cases that do not work, so that the rest is clean, and report them.

## What you leave

- The design files, clean at the last try, with every step used.
- `out.md` in your unit folder: for each image a paragraph for its readme (what is in it and why a reader could get it wrong; plain words, no case IDs,
  no numbers you did not check). Then one line per case: `<ID> built|partial|left out: <the facts that show the form>; <doubt, missing forms>`.
- `log.md`, `DONE`, and the one line that corpus-unit asks for.
