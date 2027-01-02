---
name: corpus-ntfs
description: The NTFS catalog's own scripts and guidance for the disk format conformance corpus, whose reference reader is Windows Server 2025 - the Windows machines that write and judge volumes, the engine plug-in, our own careless readers and the tables of outside readers. Use it with corpus-pipeline, corpus-discover or corpus-build whenever the format is NTFS.
---

# NTFS: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is NTFS's own. The catalog is `catalog/ntfs/`; its `rules.md` has the scope, the order of what counts as valid
(section 1), the writers, the checker and the view keys.

## What is different here

- **The reference reader is Windows Server 2025 Standard without desktop, at one build**, in a virtual machine. Old releases are writers, never judges. No Linux driver is the reference.
- **Writers:** the server (3.1), Windows 2000 (3.0 and the upgraded volume), NT 4.0 (1.2), and `mkntfs` with `ntfs-3g`, whose volumes are also the base of byte edits.
- **No complete specification exists.** Microsoft's documents decide what they define; the rest follows `rules.md` section 1.
- Never use Windows source code that Microsoft has not published, nor work derived from it, and do not search for it. ReactOS is not a witness.
- Linux `fs/ntfs` and `ntfs-3g` share their ancestry and count as ONE witness.
- A volume with an unclean log is read only on a writable child: read-only, the server lists it without replay and without any error. What the mount itself wrote is not in the listing: `rules.md` section 3 says where each value comes from.

## The Windows machines (`machines/`)

`machines/README.md`: what the user does, how the server writes, lists and compares images (`machines/server/`), how the machines are installed and run, the job language, the outside checks and their tests.
`machines/jobs/*.job` say what each volume of the old machines holds and which check proves each form. Texts from a machine have the keys blanked; base disks stay on this PC.

## Scripts (`scripts/`)

Each has its call in its header.

| Script | What it does |
|---|---|
| `plugin.py` | What the shared catalog tools need to know of NTFS |
| `phase2.py` | The engine's plug-in: host steps with `mkntfs` and `ntfs-3g` (`$FUSE`), view keys, the dump |
| `observe.py` | Observes an image from the server's read of it (`machines/server/jobs/p2.ps1`); no view comes from a Linux VM |
| `storedview.py` | Check: every listing against its stored disk (version, dirty bit, free clusters, log, names, times, the root's too); right differences are in `catalog/ntfs/stored-view-ok.tsv`. Run it after every new listing. `observe.py` uses it to correct what a mount changed |
| `stored_read.py` | The outside readers on the stored bytes of the images |
| `readers_table.py` | `readers.tsv`: what Windows and each outside reader returned for each image and case |
| `confirmed.py` | `confirmed.tsv`: which outside programs return each expected answer; also fills `README.md` and `routes.tsv` |
| `ntfsread.py`, `wofread.py` | Our own reader, with every check the broken images are about |
| `mistakes.py`, `wrongreaders.py` | The careless reader of each case, and whether its image shows the mistake: `proof-kinds.tsv`, `reader-agreement.tsv`. A new case with an image gets a line in `OF` |
| `make-keys.py`, `make-locators.py` | `keys.tsv`, `locators.tsv` |
| `test_readers.py` | Tests of the readers and tables (Linux) |
| `anchors/ntfs_structs.py` | Structs, flags and enums of Linux `fs/ntfs3` and ntfs-3g (libclang) |
| `anchors/spec-ms.py`, `anchors/spec-libfsntfs.py` | Layouts and value tables of Microsoft's pages and of libfsntfs' format description |
| `anchors/coverage-ms.py` | Which of those structures have a Microsoft description |

The anchor scripts write to `.corpus-work/ntfs/lists/`.
