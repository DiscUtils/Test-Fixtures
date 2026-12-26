---
name: corpus-squashfs
description: The SquashFS catalog's own scripts and guidance for the disk format conformance corpus - the plug-in the common tools load, the anchor extractors, the keys and locators tables, and the build allow-list. Use this with corpus-discover, corpus-invariants, corpus-version-survey or corpus-build whenever the format is SquashFS - to rerun a SquashFS extractor, read or change a SquashFS locator or key, or plan a SquashFS build.
---

# corpus-squashfs: what is particular to SquashFS

The method is in the shared skills (`corpus-pipeline` first). This skill holds only what SquashFS adds. The catalog is
`catalog/squashfs/`; its rules are `catalog/squashfs/rules.md`.

## The format, for a worker

- A read-only, write-once format. The reference reader is the kernel driver (`linux:fs/squashfs/`); it reads format 4.0 only. The
  writers are userspace tools: mksquashfs and sqfstar (squashfs-tools, reference writers) and gensquashfs, tar2sqfs and
  libsquashfs (squashfs-tools-ng, a common writer). unsquashfs, sqfs2tar and rdsquashfs are readers, not writers.
- There is **no checker** and **no log**: `expected.checker` is left out, and nothing replays.
- Nearly every structure is stored compressed: data blocks, fragment blocks and the metadata tables (inodes, directories,
  fragment, export, id, xattr). Metadata lives in blocks of up to 8192 bytes, each with a 2-byte header (bit 15 set: stored
  uncompressed). A field edit uses a base whose writer stored the structure uncompressed (mksquashfs `-noI -noD -noF -noX` and
  their kin; the exact options come from its trace), and addresses the structure as a stream offset (record-format section 5).
  A break of the compressed stream itself edits the stored bytes.

## Scripts (`scripts/`)

| Script | Writes | Notes |
|---|---|---|
| `plugin.py` | - | The plug-in of conventions section 1: `TREES` (linux, squashfs-tools with cut-off 4.4, squashfs-tools-ng), triage patterns, `CORE_WRITERS`, `VOLUME_KINDS` |
| `anchors/struct_fields.py` | `lists/on-disk/struct-fields.tsv` | Every on-disk struct of the three trees, libclang, exact offsets and sizes |
| `anchors/flags_enums.py` | `lists/on-disk/flags-enums.tsv` | Flag bits, inode types, compression ids, sentinels, compressor option values |
| `anchors/tool_options.py` | `lists/recipe/tool-options.tsv` | Options of every tool, pseudo-file types, actions, gensquashfs file-list keywords |
| `anchors/kernel_config.py` | `lists/recipe/kernel-config.tsv` | Kconfig symbols and mount options of `fs/squashfs` |
| `make_keys.py` | `catalog/squashfs/keys.tsv` | Keys records may spell (record-format section 6) |
| `make_locators.py` | `catalog/squashfs/locators.tsv` | One locator per on-disk struct; its header defines the reference kinds of `rules.md` section 5 |
| `buildcheck/buildcheck.ps1` | a report TSV | Builds each case's routes with the real writers in WSL and reads the bytes back; one recipe file per feature (`buildcheck/README.md`) |
| `buildcheck/mountcheck.ps1` | results per image | Mounts the built images on Linux 7.3 in the build VM and compares what the kernel does with `expected` |

Each runs from the repository root with `python -I <script> --help`; lists go under `.corpus-work/squashfs/lists/`.

## Build allow-list (conventions section 4)

A SquashFS image is made in one run of a writer from a source tree, a tar stream or a file listing; nothing is written to a
mounted volume.

| Where | Allowed |
|---|---|
| On the host, preparing the source tree under `$WORK/src` | `mkdir mv rm rmdir ln truncate setfattr setfacl touch chown chmod mknod mkfifo`, `$CONTENT`, `tar` (to make a tar stream for sqfstar or tar2sqfs) |
| On the host, writing the image `$IMG` | `mksquashfs sqfstar gensquashfs tar2sqfs` with options from `keys.tsv` |
| In the build VM, reading | `mount -t squashfs -o ro,loop` and `umount` of the fixture's image only |
| Field edits on `$IMG` | the builder's stream-aware byte edit (record-format section 5) |

Standard build host: the ext4 host (WSL Ubuntu 24.04, mainline linux v7.3 in the QEMU/KVM build VM, squashfs-tools 4.7.5 and squashfs-tools-ng v1.3.2 built into `/opt/corpus`); the kernel options and second-kernel rule are in `rules.md` section 4. squashfs-tools is built with its Makefile defaults (`XATTR_DEFAULT=1`), which the traces assume.

## Phase 2: building and reading a fixture

One command does the whole flow, in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`
(corpus-build). It needs `catalog/squashfs/designs/<slug>.json`. A slug starts with `squashfs-`: the engine takes the format from its first word.

| Part | What it is |
|---|---|
| `scripts/phase2.py` | The engine's plug-in: the read-only view with every inode number asked for by handle, the comparison of the driver's view with the tally, the registry of `rules.md` section 8 |
| `scripts/sqfsedit.py` | The field editor, the host step `$SQFSEDIT $IMG COMMAND ...`. Its header says how a place, a field and a value are named |
| `scripts/ops.py` | `$OPS`, source steps no common program does: a tar stream from a list of its members, files and nodes by the hundred, a socket, a file of given parts, one time for a tree |
| `tools/corpus/common/tally_squashfs.py` | The facts, read from the disk's bytes. `catalog/squashfs/case-rules.tsv` has the rule of each case |
| `scripts/make-designs.py` | Makes the designs from the build check's recipes. `survey` runs a recipe, writes its source tree, writer command and edited bytes down as steps, runs those steps, and compares the two images byte for byte; `write` writes the designs of the cases that came out the same, `plan` the fixture plan, `check` runs the rule and the wrong readers on every image, `stronger` takes a better tree from `STRONGER`, `lack` the cases without a design and why |
| `scripts/merge-designs.py` | The shared disks of `catalog/squashfs/merged.tsv` (disk, topic, case, old design): many cases made with the same options, each in `/cases/<ID>/`. `write` makes a disk's design from the cases' own designs, `try` compares an image made here, `compare` the built one, with the old images: each case's rule must hold on the same files, and each wrong reader must go wrong on the same files in the same way. A case stays on its own image when its form is the whole volume (root, number of ids, no data), when its reader spoils other cases' files or never gets as far as `/cases/<ID>`, or when its files come from writer options. The replaced designs and images are in `$CORPUS_REMOVED` |
| `scripts/recipesteps.py` | How a recipe becomes steps; used by `make-designs.py` |
| `catalog/squashfs/case-shows.tsv` | What a wrong reader returns, a line per case; `make-designs.py write` puts it into the designs. The third column names the readers that prove it; without one the line is judged only |
| `scripts/wrongreaders.py` | A model of the kernel driver's reader (`Right`), and readers with one mistake each. `--predict IMAGE` gives the word the driver should give, `--every IMAGE` the mistakes that show on it. An image that none of its case's named readers misreads stops the observation. A verdict is other data, right data, an error at a wrong place, too strict, or nothing; a failed read is never other data |
| `scripts/breaks.py` | The broken forms, one entry per invariant and break, with edits worked out on the unbroken volume; `make-designs.py breaks` tries them and writes their designs and `break-shows.tsv`, `break-plan.tsv`. A break without the check must lead to visible other data: plant it where the spoiled value points. A break on which nobody can go wrong gets no image, a gate (magic, version, compressor) excepted |
| `catalog/squashfs/reader-siblings.tsv` | For each named reader a volume close by, or another one without the case, that it reads right (`make-designs.py sibling`) |
| `catalog/squashfs/image-proofs.tsv` | What each named reader gives on each stored image; `expect.py` takes `proven` from it. Written by `make-designs.py store` over the whole set: run it after images or readers change, before `expect.py` |
| `scripts/test_squashfs.py` | Tests of the verdicts, and that tables, designs and readers name each other |

**The image is made in one run.** Nothing is written to a mounted volume, so a case is a source tree, a writer command and at most some edits.
A case decides the layout of the whole volume, so it has an image of its own; one without a folder under `/cases` is read as the whole tree.

**Same bytes in two builds.** mksquashfs and sqfstar take `-mkfs-time 1700000000`, except the pinned old versions and a case about the time itself.
The squashfs-tools-ng writers give the same bytes without an option. The source tree's times are set by the last steps.

**Attributes.** ext4 holds about 4 KiB of them per file. A source tree with more must be on a tmpfs: run the build with
`CORPUS_WORK_ROOT` on a folder under `/run`, not `/dev/shm`: `$CONTENT` makes no file under `/dev`.

**What the driver does that a reader's author may not expect**

- A handle on a volume without an export table gives ESTALE.
- Of two entries, or two attributes, with one name the first counts. A basic file has one link, whatever other names lead to it.
- The names `.` and `..` in a listing are never looked up in it, and a name above 255 bytes is listed but cannot be opened: the layer above the driver decides both.
- An index that breaks off is not an error: the lookup goes on with what was read of it.

**Memory.** A folder with many index entries, or a file of gigabytes, can take the host's memory when a script keeps what it reads.
The scripts end themselves at 6 GB a process, `wrongreaders.py` alone at 3 (`memlimit.py`, `CORPUS_MEMORY_GB`); a script that walks images imports it too.
