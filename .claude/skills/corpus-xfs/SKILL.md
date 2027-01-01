---
name: corpus-xfs
description: The XFS catalog's own scripts and guidance for the disk format conformance corpus - the plug-ins the common tools load, the list extractors, the keys and locators tables, the on-disk reader, tally part, field editor, fixture plan and break files. Use this with corpus-discover or corpus-build whenever the format is XFS - to build, observe, tally or regenerate an XFS fixture, edit fields of an XFS image, append records to an XFS log, read or change an XFS tally rule or fact, or read an XFS view, tally or dump (xfs_db, xfs_logprint). The machine itself is set up by corpus-host-setup.
---

# XFS: the catalog's scripts and guidance

The shared skills (corpus-pipeline, corpus-discover, corpus-build, ...) say what to do for any format; this skill holds what is XFS's
own. The catalog is `catalog/xfs/`. The build machine (WSL, `/opt/corpus/env-xfs.tsv`: Linux 7.3-all, xfsprogs 7.3.0) is set up by
**corpus-host-setup**.

## Scripts

| Script (`scripts/` unless a path is given) | What it does |
|---|---|
| `plugin.py`, `anchors/`, `invariants/`, `make-keys.py`, `make-locators.py` | The source trees, the list extractors, `keys.tsv` and `locators.tsv` |
| `phase2.py` | XFS's part of the build engine: mount options of the view, the driver's quiet log lines, the view's own values, the dump, the second oracle, `xfs_repair`'s verdicts, the options that replay a log, the registry texts |
| `xfs_edit.py` | The field editor, `$EDIT` in a design: `show`, `set`, `log-zero`, `log-append`. Its head lists the references, fields and values |
| `ops.py` | `$OPS` in a design: raw attribute names and link targets, a zoned format, write-back held off, a socket. Its head lists them |
| `make-plan.py` | Writes `catalog/xfs/fixture-plan.tsv` and `.md` from the valid cases (`--catalog DIR`: those of another worktree) and their tally rules; placements are its `ROUTES`, those of a rule's other forms (column `forms`) its `FORM_ROUTES` |
| `make-designs.py` | Writes the design of a planned image from the plan, recipes of `run-break.py` (`--recipes`) and the records; `stale` lists the images whose records changed, `refresh` makes their designs again, `accept` takes a hand-written one as still right. Steps by case are in `catalog/xfs/case-steps.json`; what it cannot translate it refuses, for a person to write there with `"by": "hand"`. `check-break` and `break` take break files |
| `breaks.md`, `run-break.py`, `run-breaks.py`, `break-edit.py`, `ed.py` | A break file: one edit of an image as it is run against the driver and `xfs_repair`; `$BREAK` in a design makes the same edit |
| `make-breaks.py`, `bulk-breaks.py`, `break-text.py`, `break-table.py` | Designs of broken cases from their break files, on a shared base in which a wrong number leads to other valid data; many at once; the readme's words; what the tries showed (`break-table.tsv`) |
| `prove-break.py`, `trusting-reader.py`, `xfs_checks.py` | What readers with one mistake, or with no checks, return from a broken image; `xfs_checks.py` is the right reader with the driver's checks |
| `against-answers.py` | Any stored image, broken or valid: what a careless reader returns, held against the strict and the lenient answer of its manifest. `fails both` is what `proven` means; enter it in `expect.tsv` with the reader's name. A mistake that passes the lenient answer needs another mistake or another answer |
| `wrong-readers.py`, `siblings.py`, `against-linux.py` | Proofs of the `shows` lines: a reader with one mistake, where the same reader is right, and the right reader held against the stored view |
| `record-departures.py` | Holds every design and stored image against its record's `build` and `requires` |
| `try-design.py` | Builds, tallies and observes a design in a scratch copy and prints what is wrong with it; `--facts` shows what the tally saw; `--final` is the real build. Two run at a time |
| `design-brief.py`, `design-unit.md` | The brief and the method of a worker unit that writes designs (`dispatch.py`, step `designs`) |
| `plain-rules.py` | Tries every tally rule on nine volumes nothing was done to (v5, v5 without a metadata directory, v4; fresh, used, dirty). A rule one of them meets must have a `plain` row in `catalog/xfs/rule-ok.tsv` with the reason (`rule-check.py --plain` looks at the cases of edits alone, so it calls the other rows stale). Run it after a change of a rule or a fact |
| `tools/corpus/common/xfs_disk.py` | The on-disk reader: field tables, checksums, trees, directories, attributes, dquots, the log's records, transactions and items |
| `tools/corpus/common/tally_xfs.py` | The tally part: facts from `xfs_disk.py`. No fact comes from a dump tool or the driver |
| `tools/corpus/common/tests/fixture/test_tally_xfs.py` | The reader, the editor and the rules' vocabulary, without an image; runs on Windows |
| `tests/test_scripts.py` | `make-designs.py`'s translation and watch, the rule about damage behind a replayed log; runs on Windows |

## Building a fixture

A design is `catalog/xfs/designs/<slug>.json` (a broken case's slug is its name in lower case); in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`.
The plan is `catalog/xfs/fixture-plan.md`.
A folder under `/cases` on a built disk may have an older name of its case; `fixturelib.case_folder` finds it.

- **Start from the format of `designs/xfs-val-4k-default.json`** and change what the fixture is about. It names every feature mkfs.xfs
  turns on by default (metadata directory, parent pointers, reverse map, reflink, large counters, exchange, `autofsck`); never leave
  one to the default. `-m crc=0` refuses the v5 features: name them off or leave them out as mkfs asks.
- `mkfs.xfs` refuses less than 300 MiB; the image is sparse. `--unsupported` (first option) allows less, down to a 16 MiB volume.
- A striped volume (`-d su=,sw=`) needs 600 MiB, or `--unsupported`; one AG, or a log below 64 MiB, needs `--unsupported`.
- With parent pointers every file has an attribute fork: no `di_forkoff` 0, no empty attribute fork, and 192 bytes of a 512-byte inode
  for the data fork. Cases of those forms go in a volume with `-n parent=0`. There too the build kernel gives every new file and directory an empty
  fork (it has a security module, `xfs_create_need_xattr`), a symlink none: set one attribute and remove it, before the first data, and the fork is gone.
- A case whose form is on a metadata inode has no folder of its own: name it in a step of the whole volume (the first `mkdir`).
- Reflink leaves an unwritten extent out of the clone (a hole), so no driver step shares one.
- The driver writes inodes back late: to have an earlier form on the disk before the next step changes it, `xfs_freeze -f` and `-u`.
- `-l internal` and `-l sectsize` cannot be given together, nor a log `sunit` below the block size.
- Times and inode generations of the format are pinned (`SOURCE_DATE_EPOCH`, `DETERMINISTIC_SEED`); the driver's are not.
- **Other disks**: `"devices"` with role `log` or `realtime`; the design's `mount` names them (`logdev=/dev/vdb`, `rtdev=/dev/vdc`), and
  the view, the checker, the dump and the tally get them by role. The format names them as mkfs does
  (`-l logdev=`, `-r rtdev=`).
- **Older writers**: `"writers": {"linux": "3.10", "xfsprogs": "3.2.4"}`, with the rows `env-xfs.tsv` has. xfs_db 7.3 refuses a volume with
  version 1 inodes (Linux 2.6.12, xfsprogs 1.3.0), so its dump is empty; the tally reads one.
  The records' routes also use Linux 2.6.20 and mkfs.xfs 3.1.11-g906b762f; the 32-bit (i386) Linux 3.10 of `XFS-VAL-LOG-045` has no host script.
- **Zoned** volumes: mkfs.xfs takes `-r zoned=1` on an ordinary disk, external (`rtdev=`) or internal; the driver then finds each
  write pointer from the reverse map (`xfs_query_write_pointer`). Zone gaps (`xfs-val-zoned-002`) come only from a format on a device
  with zones: `umount`, `$OPS format-zoned` (a null_blk in the VM, copied to the ordinary disk) and `mount` are its first steps. An internal section of five
  zones has room for about 20 MiB of files.
- VM steps may use `xfs_io`, `xfs_quota`, `xfs_growfs`, `xfs_freeze`, `xfs_spaceman`, `xfs_rtcp`; host steps `xfs_db`, `xfs_admin`,
  `xfs_repair` (never `-n`), `xfs_copy`, `xfs_metadump`, `xfs_mdrestore` and `$EDIT`. `fallocate -n` does not create its file, `xfs_io -f` does.
- **A dirty log**: end with a crash step. What must be in the log needs an `fsync` or `sync -f` before the cut.
  What is in the log must not depend on the speed of the build: begin with `umount`, `$OPS hold-writeback` and `mount` (no timed
  write-back or trimming), write a file of several extents with `$OPS write-direct`, and after a removal, and before the last `sync -f`,
  run `xfs_spaceman -c "prealloc -s" $MOUNT`, which waits for the workers that free inodes and preallocated blocks. An inode item holds only the last change when the inode was written back before it
  (`xfs_freeze`); an inode cluster buffer is logged only for inodes unlinked while open.

## Editing bytes

- Use `$EDIT` before `xfs_db`. `--crc recompute` or `--crc stale` must be given for every structure that has a checksum.
- `xfs_db -x -c "write FIELD VALUE"` recomputes the checksum and refuses what the verifier refuses; `write -d` writes invalid data with
  a good checksum; `write -c` writes any data and leaves the checksum wrong. After `write -c` to an AG header, `print crc` in the same
  run still says `(correct)`: look again in a new run. Version 4 has no checksums.
- `$EDIT log-append '[{"tid": 1, "items": [...]}]'` puts records after the head of a clean log, so that the log is dirty: the way to intents and items no
  writer leaves at will. A record is at most 32 KiB of data and does not wrap.
- Every record of a v5 log has a checksum of its own; `$EDIT set logdata:N` puts the cycle words back in place and out again.

## Reading: the log is replayed

The driver replays a dirty log at every mount, also a read-only one, and so does a right reader:

- **The view of a dirty log is `ro`** (with `logdev=` and `rtdev=`): the volume after the replay. Its `xfs:log_recovery` holds the driver's
  recovery lines, and observe fails when the mount did not replay. The checker's verdict is compared with it. A replay that the driver refuses is the view: the state `refused`.
- **Every other view is `ro,norecovery`**: no log is replayed, for there is nothing in it. observe reads a dirty volume so too, for the tally's
  names and the second oracle, and does not keep that listing.
- The result of a case comes from a mount with the design's own options, which replays the log.

## The checker

`rules.md` section 3. The plug-in runs `xfs_repair -n`; not clean: `-e`, then `-n` again. `-L` is never used.

- `xfs_repair -e` exits 4 when it changed something; `-n` and `-e` together are a usage error.
- **A dirty log is a verdict of its own**: `-n` warns, looks at the volume as it lies and exits 1; `-e` refuses with exit 2 and changes
  nothing: `abort`. It says nothing about damage. So whenever a mount replays the log, the plug-in also mounts a further copy
  read-write and runs `-n` on that: two more runs in the observation, on `replayed/<file>`. Damage there, or a mount the driver refuses,
  fails observe unless the design names it: `"damage_after_replay": {"refused": true|false, "lines": [a part of each line], "reason"}`,
  `lines` covering every line of the driver (refused) or of `xfs_repair -n` (damage) that says so, and none that is not there.
- **Version 1 inodes** (written by Linux 2.6.12): `xfs_repair` 7.3 does not support the volume ("V1 inodes unsupported", exit 1), so its
  cases are `unchecked`. The plug-in mounts a copy read-write, which takes the volume to version 2 inodes, and runs `-n` on that, as runs
  on `mounted/<file>`, for information and with the same rule for damage.
- The oracle compares every line of the view with the disk's inode, and reports an inode in use that the view does not list; the file
  system's own and the unlinked ones are not expected there.
- `xfs_repair` rebuilds the AG trees and zeroes the unused parts on every run, so a changed image does not mean that a fault was found.

## The kernel log

Every line of the driver is a problem line except those in `QUIET` (`phase2.py`): mounting, unmounting, a log recovery, a
quotacheck, the shutdown a crash step asks for, zone counts, the deprecation of v4 and case-insensitive names.
A normal replay is `reads-as-valid`; any other line still gives `warn-continue`.

## The tally

- Facts are `xfs:<structure>.<field>` (`catalog/xfs/facts.md`, written by `tally.py facts-md --fs xfs`). After a change of the vocabulary
  or the rules run `tally.py check-rules --fs xfs`.
- A case about something that happened, not a form on the disk (a rename), has no rule: its observation says `present: false`.
- A wrong checksum does not stop the walk: it goes in `xfs:crc.bad`; what cannot be read goes in the tally's errors.
- Metadata inodes are objects too, with flags and forks like a user's. A rule about a file or directory ends in
  `& !xfs:inode.internal` (also the bitmap, summary and quota files of a volume without a metadata directory); only a rule about
  metadata leaves it out.
- The driver's unmount record has `oh_len` 0 and its 8 bytes after the operation header all the same; mkfs writes `oh_len` 8.
- `xfs:log.*` is what the log holds, not what the volume would hold after a replay.
- In `tally-rules.tsv` a rule `-` has the reason in its note: that case is checked by hand.
- **Alternatives of a rule are forms of the case**, and one image is seldom enough: the note then starts with `partial:` and says what else
  is wanted. Forms one image can hold are joined with `&`. A form that every volume has is not an alternative: the rule asks for the other.

## Dumps

- `xfs_logprint -f FILE` takes the whole file for the log: the dump cuts an internal log out of the image first.
- `xfs_db` follows nothing on its own: the dump gives it one command file with the headers of every AG and every inode of the view.
