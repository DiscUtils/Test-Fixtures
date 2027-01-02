---
name: corpus-reiser3
description: The ReiserFS catalog's own scripts and guidance for the disk format conformance corpus - which kernel and tool writes and reads which form, how to crash a volume, how to build, edit and prove an image. Use this with corpus-discover or corpus-build whenever the format is ReiserFS version 3.
---

# ReiserFS: the catalog's scripts and guidance

The catalog is `catalog/reiser3/`. All scripts run in WSL as root from the repository root, with `CORPUS_IMAGE_STORE` set to the image store, but for `make-designs.py` and the linters.
The disks were built when the set was called `reiserfs`: their case folders are `/cases/REISERFS-...` (`stored.folder`, `catalog/reiser3/names.tsv`) and the seed of their contents is `reiserfs`.

| Script (`scripts/`) | What it does |
|---|---|
| `designlib.py`, `disks.py`, `broken.py`, `closed.py` | The designs: valid disks by Linux 6.12, one disk for each broken case, disks that older and foreign kernels write |
| `make-designs.py` | Writes `catalog/reiser3/designs/`; `--readme`, `--registry` |
| `build-disk.sh [-j N] SLUG...` | Builds, tallies, observes and lints, each with the kernel that reads it |
| `../jobs/*.sh` | What the older kernels do: run one, then build the disk of its name, which imports the result |
| `machines/run-machine.sh`, `machine-read.py` | A job in Linux 2.2.19, 2.4.37.11, 2.6.20 or 6.12 for ARM with 64 KiB pages; a listing by one of them |
| `reiserfsedit.py`, `ops.py` | Field edits by name; steps in the VM |
| `reiserread.py` | The right reader, and a wrong one for each case (`--wrong AREA-NNN`) |
| `wrongreaders.py` | Runs them on the stored images: `proof-kinds.tsv` |
| `outside-proof.py` | GRUB 2, GRUB legacy, libreiserfs and the older kernels on the stored images: observations for `readers-table.py` |
| `other-kernel.py` | The listing of the disks that Linux 6.12 cannot read: rows of `expect.tsv` |
| `listing-check.py` | Every listing against the stored disk, field by field; the log is replayed in memory only |
| `setup-kernels.sh`, `outside/build-outside.sh` | The kernels and the outside readers |

After a build: `other-kernel.py`, `expect.py images/reiser3`, `wrongreaders.py`, `expect.py images/reiser3`, `outside-proof.py`, `readers-table.py`, `listing-check.py`.
An edited valid form needs its cause in the `notes` of the record ("Cause: ..."): a writer that cannot be run, a known error, a report, or a lost write. Without one it is a row of `candidates.tsv`.

## Which writer and reader
- 3.6: Linux 6.12. 3.5: driver 3.5.34 in Linux 2.2.19, which mounts only the standard log (no `-s`), 4096-byte blocks, 64 MiB or more; or Linux 2.6.20. Upgrade: Linux 2.4.37.11 with `-o conv`.
- Linux 5.11 and later refuse a leaf whose first folder item has under 24 bytes per entry (commit d24396c5290b), which short names in a 3.5 folder give. Listings of 3.5 and upgraded volumes come from 5.10.
- Only 2.2.19 and GRUB read names over 255 bytes, only 2.4 hash code 0, only 2.6.20 an external log with device number 0, only ARM with large pages blocks of 8192 bytes and folded attribute sums.
- A 3.5 volume is refused with the options `acl` and `user_xattr`; the plug-in leaves them out.
- GRUB 2 and libreiserfs do not replay the log, so they say nothing of a log. GRUB 2 refuses files that are longer than their items; libreiserfs loses folders that go on past a node boundary. GRUB legacy replays in
  memory, but only when the transaction after the journal header's last one is there. None of them shows attributes.
- `listxattr` of 6.12 leaves out an access list at random and names an empty one that has no value: the plug-in asks for both by name.

## mkreiserfs
- Always `--format`: the default follows the host's kernel. `-u` goes with 3.6 only. Under 4096 bytes a block needs `-q`. 16384 is refused.
- `-s` other than the default gives the magic `ReIsEr3Fs`, where `s_version` counts. Smallest volume with 4096-byte blocks: 8212 blocks, with `-s 513` 532.
- `-j`: on real devices and with `-o 10`. On a plain file it stores device 0; with the log at block 0 the driver drops the first transaction of a fresh log.
- 3.x.0j takes `-v 1` or `-v 2`, refuses a plain file and asks.
- `reiserfstune --make-journal-standard` zeroes the journal header but not the log: the next mount replays old transactions, the superblock among them.

## Building
- The default mount packs tails only of files up to 3976 bytes: `-o tails=on` for a tail behind blocks, `-o notail` for none.
- Attributes of a device node: set them after a remount. ACL of a header alone: keep a group bit in the mode.
- `chattr +t` never returns on a file with bytes in 6.12: set it while the file is empty. With the log away from block 18, fsync of a file that grew can stop the kernel.
- **A lost power**: `power()` of designlib.py copies the disk while it is mounted. In a job, do all changes in one go, one fsync and the reset: later transactions write earlier ones home.
- Every mount replays the log and writes, also with `ro` and `nolog`, and so does `reiserfsck --check`: work on copies.
- The bytes of an unused leaf field (`blk_right_delim_key`) come from kernel memory and differ from build to build.
- Objects of a case whose access has to fail lie in the case's folder, else the whole volume's word counts (`rules.md` section 7).

## Checker
- `reiserfsck --check`: 0 clean; 6 on sound volumes of 3.5.34 (folder block counts) and on several edited forms. `--fix-fixable` gives 1 on a sound volume. `--rebuild-tree` wants `Yes` on stdin.
