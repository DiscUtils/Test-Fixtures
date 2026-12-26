---
name: corpus-ext4
description: The ext4 catalog's own scripts and guidance for the disk format conformance corpus - the plug-in the common tools load, the source fetch, the anchor and invariant extractors, the keys and locators tables, and the Phase 2 plug-in and tally part. Use this with corpus-discover, corpus-invariants or corpus-build whenever the format is ext4 - to fetch ext4 sources, rerun an ext4 extractor, build, observe, tally or regenerate an ext4 fixture, read or change an ext4 case rule or fact, or read an ext4 view, tally or dump (debugfs, dumpe2fs). The machine itself is set up by corpus-base-setup.
---

# ext4: the catalog's scripts and guidance

The shared skills (corpus-pipeline, corpus-discover, corpus-build, ...) say what to do for any format; this skill holds what is
ext4's own. The catalog is `catalog/ext4/` on branch `corpus-ext4`. The build machine (WSL, the pinned e2fsprogs, the v7.3 VM
kernel, `/opt/corpus`) is set up by **corpus-base-setup**; run it and its smoke test before anything here that builds or observes.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | What the common tools need to know about ext4's git trees: `TREES` (linux, e2fsprogs; release tags and cut-offs), `BLOCK_IO`, `WRITER_COMMAND`, `LIBRARY_API`, `SAMPLE_FILE`, `INCLUDE_ROOTS`, `derived_names`. `tools/corpus/common/gitrel.py` loads it from `.claude/skills/corpus-ext4/scripts/plugin.py` |
| `tools/corpus/common/fetch-sources.sh --fs ext4` | Fetches every git source of `catalog/ext4/sources.json` into `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` (blobless, sparse), writes the resolved commits back; `--tag TAG` for the version survey's older releases |
| `anchors/` | The on-disk and recipe anchor extractors (struct fields of ext4, jbd2 and the shared headers with libclang; feature and inode flags, enums, ioctls, mount options; mke2fs and the other tools' options) into `.corpus-work/ext4/lists/` |
| `invariants/` | The invariant list extractors: check sites, checksums, e2fsck problem codes, the e2fsprogs test images |
| `make-keys.py`, `make-locators.py` | Write `catalog/ext4/keys.tsv` and `locators.tsv` from the recipe and on-disk lists |
| `phase2.py` | ext4's part of the Phase 2 engine (`tools/corpus/phase2/`, corpus-build "The engine and a format's plug-in"): the environment file `/opt/corpus/env.tsv` with the pinned e2fsprogs and its `MKE2FS_CONFIG`, the format time, the external journal device as `-img1`, the host tools and the words `$JIMG`, `$TUNE2FS`, `$FUSE2FS`, `$OLDVM`, the `ro,noload` view with the ext4 inode values and sysfs files, the dump, the second oracle, e2fsck's exit codes, the registry texts |
| `fc-tail/` | `fc.py IMG` checks every tail checksum of a fast-commit area. An edit inside a fast commit needs its tail's checksum right, or the replay stops before the edit, and the value differs in every build: build ext4-4k-inv-fastcommit-005 to -008 and -004-valid-crc with `fc-tail/bin` first on PATH, whose `python3` writes their edit files (`catalog/ext4/designs/*.debugfs`, so git shows them changed) from the image just built. A plain build and `replay.py` use the last such file, whose checksum is wrong for them |
| `tests/test_logdump.py` | A `debugfs logdump` that never ends is stopped |
| `tests/test_observe.py` | The parts that run without WSL: the content generator, the second oracle over the tally's facts, flag names. `python .claude/skills/corpus-ext4/scripts/tests/test_observe.py` |

The tally part is `tools/corpus/common/tally_ext4.py`: the only code that turns `dumpe2fs` and `debugfs` output into facts (observe
takes every dump value its oracle needs from these facts). Paths in a script's header are relative to the repository root.

## Building a fixture

Each fixture has a design file `catalog/ext4/designs/<slug>.json` (corpus-build section 2; the plan is `catalog/ext4/fixture-plan.tsv`
and `fixture-plan.md`, the base fixture made with `mkfs.ext4`'s defaults beside the fixed label, UUID and hash seed). One command
does the whole build flow, in WSL as root from the repository root:

```sh
bash tools/corpus/phase2/build-design.sh <slug>
```

It runs `new-fixture.py` (`--rebuild` when the fixture exists), `build.py`, `tally.py fixture`, `tally.py aimed` (up to three
builds, two when both miss the same cases, then a note), `regen-fixture.py` (observe, the readme's facts, one validation), `replay.py` and `lint-fixture.py`, and prints
the stored VHDX's size and the disk's. Its work folders are under `$CORPUS_WORK_ROOT` (default `/root`).

- `prepare.py` and `build.py` (`tools/corpus/phase2/`) read the design file as `--packing`: a file whose top-level `slug` is the fixture's. The cases the
  build aims at are the IDs its steps are tagged with (`"case": [...]`), logged as each step's `cases_introduced`.
- `prepare.py` formats at the smallest size that keeps the configuration: from 1 MiB (design size `auto`; an explicit size is the
  start), doubling while mkfs refuses or the image loses a feature, the block size or the inode size of a 1 GiB reference format (a
  journal needs 2048 blocks, so `-b 4096` with a journal starts at 8 MiB), each retry a note. Then one VM boot mounts, creates
  `/cases`, syncs and unmounts. It fills the build record's `dependencies` (`mkfs.ext4 -V`, `uname -r` in the VM, `qemu-system-x86_64
  --version`).
- `build.py` runs the design's `steps` grouped by where they run. Each run of VM steps is one boot (`vmjob.py steps --file`: mount
  with the design's mount options, each step logged with its cases and checked against `formats.STEP_TOOLS` and the quota tools `phase2.py` adds, then sync and unmount);
  a step's argv may use `$MOUNT` (the mount point), `$SEED` (the slug), and a leading `$CONTENT` or `$FSOP`. Host steps run on the
  unmounted image (`$IMG` in a design) and are checked against `phase2.py`'s `HOST_TOOLS`; a note follows each group. A step may set
  `"may_fail"` (host steps), and the design may set `"kernel_warnings_expected"` for a state that makes the driver warn. When a step
  runs out of space (ENOSPC), the build restarts at twice the size, up to 4 GiB, with a note. The finished image (and each other
  file of the fixture) is written into the image store (env `CORPUS_IMAGE_STORE`, default `images/ext4` of the main checkout; never
  git) as a dynamic VHDX with 1 MiB blocks, `<slug>-img<N>.vhdx` (`fixturelib.store_image`), without the logger.
- **Image size** (corpus-build section 1): any apparent size, sparse throughout, at most about 1 GiB of real data per fixture
  (`ext4-4k-largedir-huge`, `ext4-4k-verity-deep-tree` and the VERITY-021 and VERITY-022 fixtures are accepted with more). prepare's
  doubling stops at 4 GiB (`envlib.MAX_SIZE`); a design gives a larger size explicitly. The work images are raw files on WSL's ext4,
  which keeps holes and stops at 16 TiB per file: a larger disk is built with `CORPUS_WORK_ROOT` on an XFS mount (a sparse XFS image
  on WSL's ext4, loop-mounted), and the tally's and replay's work goes there too. Never a full-size write.
- **Large verity files are zeros with marked blocks.** A protected file of gigabytes or more is holes (zeros) except a few
  data blocks written with the content generator: the first and the last data block, and on each side of every point where a
  hash block of some tree level fills up and the next begins (data blocks H^k - 1 and H^k, H the hashes per tree block, for every
  H^k below the block count). The Merkle tree is then almost all repeated zero-block digests, so the stored image compresses
  well, while a reader that indexes the tree wrongly at one of those points still reads a mismatching digest. Never fill such a
  file with generated data throughout (`ext4-4k-verity-1k-max`, `ext4-4k-verity-4k-max`: a `$CONTENT write --ranges` of the
  marked blocks, then `truncate -s` to the size, then `$FSOP verity`).
- **Reading a stored image.** Every tool that reads a disk unpacks it sparsely from its VHDX into a raw work file
  (`fixturelib.unpack_image`, `qemu-img convert -O raw`; `tally.py` into a temporary folder under `$CORPUS_UNPACK_DIR`): `observe.py`
  unpacks once into its copy `a` and makes `b` and `c` sparse copies of it; the VM gets the raw copies as `/dev/vda`, ...; the
  checker's change is judged on the disk bytes (`fixturelib.same_content`), the store file is hashed before and after.
- **Host step output and time.** `envlib.log` keeps only the last MiB of a logged command's output (`LOG_OUTPUT_CAP`) and kills a
  command still running after an hour (`LOG_TIMEOUT`) with its children; the build then fails.
- **Design keys beyond those**:
  - configuration `"exact_size": true` (an explicit size): format once at that size, no 1 GiB reference (a `-g` whose reference
    takes meta_bg; a `-E resize=N` the reference refuses). `"format_env": {"MKE2FS_FIRST_META_BG": "1"}`: variables the format
    runs with (the plug-in's `FORMAT_ENV_NAMES`), in its logged `env` prefix.
  - configuration `"journal_device": {"format": ["mke2fs", "-O", "journal_dev", ...], "size": "8M"}`: an external journal device
    `<slug>-img1.dd` (stored as `<slug>-img1.vhdx`, manifest role `journal`, tallied: `tally_ext4.SIBLING_ROLES`), made after
    each truncate (`truncate --size` to its size, then mke2fs, so `-E lazy_journal_init=1` keeps a large device sparse); the format names it
    `-J device=@LOOP@` (run through `tools/corpus/common/loopdev.py`, the file on a loop device); every VM boot has it as
    `/dev/vdb`, so the mount options say `journal_path=/dev/vdb`; observe gives e2fsck `-j`. A device of 1024 blocks is too short
    for the kernel ("JBD2: Journal too short"): 2048 blocks or more.
  - host steps: `"env": {"NAME": "value"}` (logged as `env NAME=value ...`: e2fsprogs' test_io cut points `TEST_IO_BLOCK=B
    TEST_IO_WRITE_ABORT=N` stop e2fsck, tune2fs or resize2fs right after the N-th write starting at block B, exit 134 with
    `may_fail`); `"hostname": "NAME"` (a UTS namespace of its own, so e2fsck's MMP block holds no machine name); `$JIMG` (the
    journal device), `$IMG2` (a second volume `<slug>-img2.dd`, role `volume`), `$OTHER` (a throwaway work file);
    `$POKE $JIMG OFFSET HEX [ELSE_HEX]` (bytes written into the journal device at OFFSET, a sum such as `1024+56`, checksums left
    stale: `tools/corpus/common/poke.py`; debugfs will not open a journal device, EXT4-INV-JOURNAL-020 and -021);
    `$LOOPDEV FILE -- TOOL ...` (TOOL with FILE on a loop device as `@LOOP@`; mke2fs may then attach another file than `$IMG` to
    the journal device); `mke2fs`/`mkfs.ext4` only with `-S`, or in a step with `"reformat": true` (a format over the volume the
    earlier steps made, ext4-1k-stale-inode-table; the design's `content` says `null` for each former file);
    `truncate --size SIZE $IMG` to grow the image before an online resize, or to cut it in a step with `"cut": true`
    (`-s` is the format's truncate, where replay starts).
  - VM steps: `$TUNE2FS ... $DEV` (the design's writer's tune2fs, by default the pinned one, on `/dev/vda`, no other path); `quotacheck`, `quotaon`, `quotaoff`,
    `setquota` (the `quota` package of corpus-base-setup); fsop `resize`, `tune-sb`, `readdir` (a damaged directory met on
    purpose: with `errors=remount-ro` the journal aborts; the boot then ends without `sync`).
  - crash steps may be followed by host steps (nothing mounts the image again), and may carry `"during_verity": "$MOUNT/<file>",
    "after_blocks": N` (the crash lands while FS_IOC_ENABLE_VERITY builds that file's tree).
  - `"writers": {"linux": "7.3-debug"}`: the CONFIG_EXT4_DEBUG kernel (`setup-vm-kernel.sh --debug 7.3`; `fc_debug_force`).
    Other variant writer rows: `linux@7.3-qfmtv1` (CONFIG_QFMT_V1, the old vfsold quota format; `--qfmt-v1`) and
    `e2fsprogs@1.47.4-nofortify` (no _FORTIFY_SOURCE: the 49th journal-device user, which the pinned build aborts on).
    `e2fsprogs@1.47.4-gdtspill` (mke2fs laying out a descriptor run longer than its group: no overhead refusal, no meta_bg
    switch, `-g` down to 8; EXT4-INV-LAYOUT-025, with `sparse_super2` and `-E num_backup_sb=0` so no backup superblock collides
    with the spill, and `"exact_size": true`, since the 1 GiB reference of such a `-g` does not fit).
  - a VM step's `"kernel": "<version>"` boots that kernel for its step group (groups split where the kernel changes; logged as
    vm-run.sh `--kernel`, so replay boots it again): two writer kernels in one design (EXT4-XATTR-033).
  - a host step's `"user": N` runs it as that user (`setpriv`, logged); as the design's first step a whole mke2fs format of `$IMG`
    as that user is allowed (EXT4-OWNER-006: mke2fs before 1.42.8 gives the root directory to the user who ran it).
  - host step `$FUSE2FS -- TOOL ARGS...` (TOOL one of truncate, touch, mkdir, rm, rmdir, mv, ln, chmod, chown, setfattr; `@MNT`
    the mount point) runs through `tools/corpus/common/fusemount.py` with the fuse2fs of corpus-base-setup (EXT4-STATE-008).
  - host step `$OLDVM KERNEL JOBFILE $IMG` (KERNEL `2.x` or `7.3-arm64-64k`, an env.tsv `linux@` row; JOBFILE a repository
    path beside the design, `<slug>.<what>.oldjob`): one boot of that kernel through the initramfs route (corpus-base-setup's `vm/oldvm.sh`), whose
    only userspace is the static `oldinit` running the job's lines (mount, umount, sync, mkdir, create, fill, pwrite,
    fallocate, setflags, utime, groupadd, verity, stat; see the head of `vm/oldinit.c`); a word `@INO:/PATH` is put in place by
    oldvm.sh with the inode number of /PATH on the image. It is for writers WSL's userspace cannot run under: the v2.6.28 driver
    (`ext4-4k-kernel-2-6-28`, `-journal`) and the arm64 guest with 64 KiB pages (`ext4-16k-verity-64k-pages`). Prepare's boot and
    every VM step stay on the pinned v7.3, so a design writes its files there and leaves only the old writer's own operation to
    the job. The v2.6.28 driver mounts no volume without a journal unless given `journal=<inode>` (EXT4-JOURNAL-052), and refuses
    metadata_csum read-write. The boot's lines are the host step's logged output; replay runs it again.
  - fsop `read` (the whole file, so the driver knows its holes), `freeze` (FIFREEZE, before a crash step) and `swap-boot` (EXT4_IOC_SWAP_BOOT).
  - Quota pitfalls: vfsold files need the `7.3-qfmtv1` kernel; `usrjquota=` names a file in the root folder (link the subject
    there before quotaon); quotacheck needs `usrquota`/`grpquota` or `usrjquota=` among the mount options; tune2fs 1.42.4 reads
    only vfsv1 files.
- Every command is logged by `fixture-log.py` (`--on linux-host`); the VM logs into `/job` with `--on build-vm` and its record is
  merged on the host. The logger writes `$REPO`, `$WORK` (`/root/corpus-build-<slug>/<slug>`), `$TOOLS` (`/opt/corpus`) and, in
  the VM, `$MOUNT` (`/run/m`) for the real paths.
- `vmjob.py replay --file` runs logged commands in one VM boot with the placeholders put back: the VM part of
  `tools/corpus/common/replay.py <slug>`.
- **Older writers.** A design's top-level `"writers": {"e2fsprogs": "1.43.3", "linux": "3.6"}` builds with that release
  instead of the pinned one (corpus-base-setup step 7 builds them; `envlib.use_writers`): the older e2fsprogs runs by full path
  with its own `mke2fs.conf` (passed as `env MKE2FS_CONFIG=` in the logged argv, so the log replays with it), host steps of
  `HOST_TOOLS` too; every VM boot uses the older kernel (`vm-run.sh --kernel`), and `replay.py` boots the kernel each logged
  call named. The build record's dependencies name the version and commit. Observe never selects a writer: the view, the dump,
  the tally and the checker run use the pinned v7.3 and e2fsprogs 1.47.4. Slugs: `ext4-<bs>-e2fsprogs-1-43`,
  `ext4-<bs>-kernel-3-6` (no dots: new-fixture refuses them). A format the older kernel refuses must drop the feature
  (`^metadata_csum_seed` before v4.4, `^metadata_csum` before v3.5).
- Points to know:
  - Write the readme's purpose after the first build: `regen-fixture.py` writes the facts paragraph and keeps the purpose.
  - Set `-N` when a design makes thousands of files, or the size doubling grows the image for inodes.
  - A host step's command file (`debugfs -f`) lives beside the design in `catalog/ext4/designs/`, given by its repository path.
  - `-E hash_alg` does not exist in mkfs 1.47.4. Set the default hash with a host step `debugfs -w -R "ssv def_hash_version tea"`.
  - The build kernel lacks the Adiantum, HCTR2 and AES-128 fscrypt modes.
  - A volume the driver refuses to mount gets a view of its volume line alone (`"state": "refused"`).

**Rebuilding a fixture from scratch.** The build appends to the build record's log, and `new-fixture.py` refuses a taken slug, so
start with `new-fixture.py ext4 <slug> --rebuild` (deletes the images and generated sidecars, keeps the readme); `build-design.sh`
does this. A rebuild is not byte-identical (times, random inode generations and the checksums seeded by them), but block placement
and file content are, since the VM has one CPU (below). A rebuild of a fixture with encrypted directories also invalidates its
unlocked fixture, which `new-fixture.py --rebuild` names: start that one again and regenerate it (below).

**Pass every format option explicitly.** The design's format command spells `-b 4096 -I 256` and pins the UUID, the hash seed and the
label; `MKE2FS_CONFIG` is the `mke2fs.conf` built with the pinned e2fsprogs. Never rely on the size types of `mke2fs.conf`: at 64 MiB
its `small` type picks 1 KiB blocks. The format time is pinned (`E2FSPROGS_FAKE_TIME`, `phase2.py`); the superblock times the driver
writes, inode generations (random, fs/ext4/ialloc.c:1294; FS_IOC_SETVERSION is refused under metadata_csum, ioctl.c:1561), the
journal and the checksums over them vary per build. Byte identity is not a goal.

## Unlocked fixtures

`ext4-4k-crypt`, `ext4-4k-max`, `ext4-1k-dense` and `ext4-4k-inline-1k-inode` hold encrypted directories and are observed without the
keys; each has an `<slug>-unlocked` fixture that shares its image (fixture.md section 9):

```sh
python3 tools/corpus/common/unlock-fixture.py ext4 <slug>      # manifest naming <slug>-img0.vhdx, keys file, build record (no steps)
# write the purpose in images/ext4/<slug>-unlocked.readme.md, then:
python3 tools/corpus/common/regen-fixture.py ext4 <slug>-unlocked
```

observe reads the owner's image, uses the owner's slug as the content seed, reads the reader run's mount options from the owner's
log, runs proofs only where the owner's build had them, and passes `--keys images/ext4/<slug>-unlocked.keys.json` to every VM job:
`vmjob.py` adds the keys right after the mount with `fsop.add_keys` (the kernel's v2 identifier is checked against the file). The
keys are fsop's throwaway test keys derived from the owner's slug; v1 and v2 policies are told apart by the context size the owner's
tally shows (`ext4:inode.xattrs` `c`: 28 or 40 bytes). The driver reports an encrypted symlink's size as the target length with or
without the key, not i_size, so the oracle compares neither.

## The view and the tally: which values come from the driver, which from the dump

The registry of the view's scoped keys is `catalog/ext4/rules.md` section 8; the tally's facts are listed in `catalog/ext4/facts.md`,
generated from `VOCABULARY` in `tally_ext4.py` (`tally.py facts-md --fs ext4`; `tally.py check-rules --fs ext4` fails when it differs).

- **The view, from the driver** (inside the VM, the image mounted `-o ro,noload`): lstat and statx (including `btime`),
  `FS_IOC_GETFLAGS` (`ext4:flags`), `FS_IOC_GETVERSION` (generation), `FS_IOC_FSGETXATTR` (project ID), `FS_IOC_FIEMAP` with and
  without `FIEMAP_FLAG_XATTR`, listxattr/getxattr, readlink, `SEEK_DATA`/`SEEK_HOLE` (content holes), statfs, `FS_IOC_GETFSLABEL`,
  `FS_IOC_GETFSUUID`, `/proc/self/mountinfo` (mount options) and `/sys/fs/ext4/<dev>/`. An entry line carries `mode_octal`, content
  as `{sha256, holes}`, and `name_raw` or `target_raw` only for a name or target that is not valid UTF-8.
- **The tally, from the dump** (`tally_ext4.py`, raw tools on the host): every fact is `ext4:<structure>.<field>`. The structures:
  `sb` (each `dumpe2fs` header line; word lists as tag families `ext4:sb.feature.*`, `ext4:sb.flag.*`,
  `ext4:sb.default_mount_option.*`; the state as `ext4:sb.state.clean`, `not_clean`, `errors`), `jsb` (the journal section,
  `ext4:jsb.feature.*`), `bg` (`ext4:bg.descriptors`, one object per group, and computed group facts), `vol` (computed volume
  shapes), `journal` (logdump counts), `mmp` (`dump_mmp`), `inode` (each `debugfs stat` field once: `ext4:inode.flag.*` tags,
  times in seconds with their `_extra` words, the xattr listing, the block map; unparsed lines in `ext4:inode.unparsed`), `extent`
  (`ext4:extent.tree` from `debugfs ex`, its depth and leaves), `blockmap`, `symlink`, `xattr`, `acl` and `dir` (`ls -p`,
  `htree_dump`). Each is marked `read` or `computed` in `facts.md`; a computed fact exists only where a case rule uses it. No driver
  interface gives the extent tree's index levels, so those are dump-only; FIEMAP gives the leaves, which the oracle compares.
  debugfs prints `block_dump` and `id` offsets in octal.
- **The case rules** are `catalog/ext4/case-rules.tsv`. Volume atoms are those starting with `ext4:sb.`, `ext4:jsb.`, `ext4:bg.`,
  `ext4:vol.`, `ext4:journal.` or `ext4:mmp.` (`VOLUME_PREFIXES`); all other atoms of a conjunction hold on one inode.
- **The second oracle** compares every value both report (object, type, mode, owner, size, nlink, xattrs, blocks, user-visible
  flags, generation, project ID, FIEMAP against the extent leaves, symlink target, the four times; label, UUID, block size, inode
  count, free counts), object by object number. A difference is a disagreement, investigated, never settled by picking one.
- On 128-byte inodes the driver reports project 0 where debugfs prints none. The oracle does not count that as a disagreement.
- On bigalloc the group free counts and `Overhead clusters` are clusters, and statfs reports blocks. The oracle multiplies by the
  cluster ratio.

## Known pitfalls

- **debugfs renders 1950 as 2086.** e2fsprogs 1.47.4 `debugfs` shows the time `0xdb3aea00:00000000` (1950-06-15) as 2086-07-21:
  libext2fs `__decode_extra_sec` (`lib/ext2fs/ext2fs.h:599-607`) adds the epoch bits to the unsigned 32-bit base without sign
  extension. The driver and the raw field agree on 1950. The tally part decodes the raw field and reports the rendering in
  `dump_self_inconsistent` with that cause; a proof line quoting the rendering is warned about in the fixture's readme. Unverified
  lead: `ext2fs_inode_xtime_set` (`ext2fs.h:618-628`) masks the base with `0xfffffff` in its large-inode branch.
- **`/proc/fs/ext4/<dev>/` exists only while mounted.** The v7.3 kernel creates `options`, `mb_groups`, `mb_stats`,
  `mb_structs_summary`, `es_shrinker_info` and `fc_info` under `/proc/fs/ext4/vda/` for a mounted filesystem, and removes the
  folder at unmount. A proc file has size 0, so `test -s` says empty: read it with `cat`, while the volume is mounted.
- **The VM's `/job` is deleted when the command exits 0.** What the host needs comes back on stdout: `vmjob.py` prints one
  `@@CORPUS-RESULT@@ <json>` line. `vm-run.sh --keep-job DIR` copies `/job` back whatever the outcome.
- **Words in a packed fixture** are fixture-wide (one reader mount, one `e2fsck -f -y`); a word that differs from Phase 1's is
  diagnosed on an isolated scratch fixture first (corpus-build section 3).
- **Running from Windows:** `wsl.exe -- bash -c '...'` expands `$` in the Windows shell first; put commands in a script file and run
  the file. From Git Bash set `MSYS_NO_PATHCONV=1`. Scripts copied from a Windows checkout may need CRLF stripped.
- **Every e2fsprogs here is built with _FORTIFY_SOURCE**: a 49th journal user (EXT4-JOURNAL-097) aborts mke2fs ("buffer
  overflow detected") before anything is written.

## Existing triggers and proofs

`catalog/ext4/triggers/<CASE-ID>.sh` (with `.post.sh` host steps) and `catalog/ext4/proofs/<CASE-ID>.sh` are data of the fixtures
built per case (the pilot and the first fixtures); `packing.json` and `packing-pilot.json` are their packing. The observe script runs
a fixture's proofs where its build had them and copies each proof's `# view-fields:` line into the tally entry's `proof.fields`.
No new trigger or proof is written.

## The view of a disk with a log

Of a disk whose log holds something the view is what v7.3 shows after it replayed the journal, on a copy. `observe.py` writes it;
`tools/corpus/phase2/view.py <slug>...` (WSL as root) writes it alone again, with the manifest's `views` entry, and touches no dump,
tally, word or image.

- **Which disks**: the tally's `ext4:journal.needs_recovery`, and a journal superblock whose `s_start` is not 0 (an external
  journal's superblock is no fact of the tally: the needs_recovery feature decides there). A disk with an empty log is read `ro,noload`:
  jbd2 replays nothing with `s_start` 0, fast-commit tags included, and on a writable copy the driver clears the orphans in that mount too
  (`orphan cleanup on readonly fs`), so the view shows them gone.
- **A log that is broken** (INV-JOURNAL): the driver's own mount refuses the disk, and so does the strict answer. Where the facts show a log to replay, the view is that refusal
  and `lenient` carries every line. Only for a log that the driver would not get to replay (18 disks, INV-JOURNAL-001 and others) is the view read `ro,noload`, since the lenient
  answer is based on that listing (`"open": "refuses"`, `"linux": "ok"`).
- **Mount**: `ro`; `rw,noatime` on a volume whose journal superblock has fast commits (with an external journal: the volume's
  `fast_commit`), since v7.3 cannot replay a link or a range on a read-only mount
  (`ext4_journal_check_start` refuses the handle: `error loading journal`). `journal_path=/dev/vdb` where the build's mount names it.
  The volume record of a `rw` view shows `rw` and no `rdonly`.
- **Left out** (`formats.without_run_values`): every time, of an entry or a `*_time` of the volume record, that falls in the run that
  made the view and after the image's build (the replay stamps the clock of the moment on the folders and inodes that it changes), and
  `ext4:sysfs_lifetime_write_kbytes`, which counts that mount's writes. A stored time, a future one too, stays.
- A recovery that the driver refuses is the result: the view is the volume line, `state` `refused`, and a lenient answer adds the lines. That a recovery ran is checked
  in the VM (`ro`: needs_recovery cleared; `rw`: the kernel's `recovery complete`).
- Where the writer synced before the crash, the metadata is in its home blocks too, and a replay changes no entry: such a
  disk does not catch a reader that ignores the log.
