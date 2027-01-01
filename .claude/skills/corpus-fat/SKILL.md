---
name: corpus-fat
description: The FAT catalog's own scripts and guidance for the disk format conformance corpus (FAT12, FAT16 and FAT32 as one catalog; not exFAT) - the plug-in the common tools load, the source fetch, the list extractors, the keys and locators tables, the tables and scripts that design and prove the images, and the allow-list of build commands. Use this with corpus-discover or corpus-build whenever the format is FAT, FAT12, FAT16, FAT32, vfat, msdos, dosfstools or mtools - to fetch FAT sources, rerun a FAT extractor, or read or change a FAT case table, key, locator or build rule.
---

# FAT: the catalog's scripts and guidance

The shared skills (start with corpus-pipeline) say what to do for any format; this skill holds what is FAT's own. The catalog is `catalog/fat/`.
FAT12, FAT16 and FAT32 are one catalog: the variant follows from the cluster count, and is a setting in `requires` and `variants` where a writer
option fixes it (`mkfs.fat:-F`), otherwise a `prose` variant (record-format section 5). exFAT is a separate format.

## Sources

`catalog/fat/sources.json`: Linux `fs/fat/`, `fs/nls/` and `include/uapi/linux/msdos_fs.h` (the authority, class
`reference-implementation`); dosfstools (`mkfs.fat`, `fsck.fat`, `fatlabel`); mtools (a common writer, a release tarball unpacked
as an `archive` source); the Microsoft FAT specification `fatgen103` (a `document`, converted to text with tables as tab-separated
rows); FreeDOS `kernel` and `format` (open DOS writers for the forms DOS and Windows write that Linux does not). The FreeDOS trees'
cache folders are `kernel` and `format`, the last part of their repository URLs. Fetch with `tools/corpus/common/fetch-sources.sh
--fs fat`; the mtools tarball and the specification are downloaded once by a worker, with the user's approval.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | `TREES` (linux, dosfstools; release tags and cut-offs), `INCLUDE_ROOTS`, `BLOCK_IO`, `WRITER_COMMAND`, `SAMPLE_FILE`, `derived_names`, `CORE_WRITERS`, `VOLUME_KINDS` |
| `anchors/struct_fields.py` | Fields of every on-disk struct of linux, dosfstools, mtools and FreeDOS (libclang), offsets and sizes in bytes |
| `anchors/constants.py` | Attribute and case bits, name markers, LFN constants, FAT entry values, cluster-count limits, media bytes, signatures, state bits; the NLS code pages |
| `anchors/spec_layout.py` | The specification's structure tables and its rule sentences (the shape `spec-anchors.py` does not read) |
| `anchors/tool_options.py`, `mount_options.py`, `ioctls.py` | The recipe lists: mkfs.fat, fsck.fat, fatlabel, mtools and FreeDOS format options, mtools configuration, mount options, ioctls |
| `try-builds.sh`, `try-builds.py` | Run build routes written as jobs (commands, expected bytes) in one boot of the build VM: image bytes, `fsck.fat`, mount and listing against the record; `--self-test` |
| `invariants/fsck_messages.py` | `fsck-messages.tsv`: every inconsistency message of fsck.fat and the action it offers or takes |
| `invariants/reader_checks.py` | `reader-checks.tsv`: every site where the linux reader reports corruption or refuses an on-disk value, and the `errors=` option |
| `invariants/copies.py`, `reserved.py` | `copies.tsv` (checksums, redundant copies, values that must agree) and `reserved.tsv` (reserved and must-be-zero field groups) |
| `invariants/fsck_tests.py` | `fsck-tests.tsv`: the dosfstools test suite (`tests/`), the damage each image holds and the messages and exit code expected |
| `make-keys.py`, `make-locators.py` | `catalog/fat/keys.tsv` and `locators.tsv` |

## Build commands

The allow-list for fixture steps.

| Where | Allowed |
|---|---|
| In the build VM, on the mounted volume (`vfat` or `msdos`) | `mkdir mv rm rmdir truncate touch chmod fallocate sync mount umount` (mount and umount only of the fixture's device at `$MOUNT`), `$CONTENT`, `$FSOP` (FAT attribute ioctls) |
| On the host, on the unmounted image | `mkfs.fat fsck.fat fatlabel` (dosfstools), the mtools commands that write (`mformat mlabel mattrib mcopy mmd mren mdel mrd`), with `$IMG` |

## Building and reading a fixture

One command does the whole flow, in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`
(corpus-build). It needs `catalog/fat/designs/<slug>.json`. A slug starts with `fat-`: the engine takes the format from its first word.
Designs are not written by hand: change the tables, run `make-designs.py try <slug>`, then build.

| Part | What it is |
|---|---|
| `scripts/phase2.py` | The engine's plug-in: the read-only view, its comparison with the tally, `fsck.fat`'s verdicts, the registry of `rules.md` section 8 |
| `scripts/fatedit.py` | The field editor, the host step `$FATEDIT $IMG COMMAND ...`. Its header lists the commands, `fatvol.py` how a place or a cluster is named |
| `scripts/ops.py` | `$OPS`: attributes by ioctl, files by the hundred, names given as bytes, files written in turn |
| `tools/corpus/common/tally_fat.py` | The facts, read from the disk's bytes (`catalog/fat/facts.md`). `tally-rules.tsv` has the rule of each case |
| `scripts/designlib.py`, `cases_*.py`, `breaks_*.py` | The tables: each image with its format command, steps, cases, rules and the mistakes that show it. `cases_*.py` holds the valid forms and most others, `breaks_*.py` broken forms, one per image |
| `scripts/make-designs.py` | `try` builds the images of the tables on a loop mount in seconds, checks rule, reader and `fsck.fat`, and writes the designs; `tables`, `registry`, `plan` write the files of `catalog/fat/` |
| `scripts/fatread.py`, `mistakes.txt` | A reader that does what the pinned driver does, and the same reader with one named mistake |
| `scripts/wrongreaders.py` | What a mistake changes on an image. A case whose mistake changes nothing stops the observation |
| `scripts/judged.py` | Whether the manifest's answer catches a mistake (`catalog/fat/reader-mistakes.tsv`); a row with `proven` in `expect.tsv` rests on it |
| `scripts/siblings.py` | For each valid image and mistake, a volume that the reader with the mistake reads right (`catalog/fat/siblings.tsv`). Run it on the images of `make-designs.py try --keep`, after a new case or mistake |
| `scripts/against-linux.py` | The right reader against the stored views. `catalog/fat/linux-differs.tsv` holds the differences that stay, with who is right. Run it after a change of `fatread.py` and after a batch |
| `scripts/record-departures.py` | Every design against the `build` of its records. `catalog/fat/departures.tsv` settles what departs, with why. Run it on the trial images before a build, and with `--built` on the stored ones |
| `scripts/read-through.py` | The images where an edit does a writer's work, or that were checked by eye: is every file there with its content? Fills the column `read` of `departures.tsv` |
| `scripts/refused-trees.py` | The volumes that Linux refuses: what a reader that takes them finds, and what mtools gives (`catalog/fat/refused-trees.tsv`) |
| `scripts/checker-words.tsv` | A word of the repair, judged by the views, that a design accepts, with the reason |
| `scripts/prove-tally.py` | That a changed byte changes the tally |

**Folder names on the disks.** The files of a case stand under `/cases/<folder>`, and the folder names on built disks are older than the case
names; `catalog/fat/names.tsv` translates, and `designlib.FOLDERS` reads it, so the tables build the same bytes. `im.left(FOLDER)` holds steps
whose files stay on an image for no case. A new case gets its own name as the folder.

**A rule must not hold by chance.** Two things of a volume differ from build to build: the clock's times (the fine part of a creation time
most of all), and the short name of the fifth and later file whose names begin alike, which has four digits of the clock in it. The case folders have such
names. A rule over a time names a fixed date too; one over a tail or a checksum says what else the entry has. The replay finds a rule that does not.

**Mounted steps before edits.** An Image with `defer=True` puts every step on the mounted volume first: one boot, and no mounted write over an edit.

**A broken image holds one fault** and is one case. What a careless reader finds is laid only where nothing sound lies: free clusters, slack, sectors behind the volume, or a real second copy. No
sound data is written over to give it something to find. Where it then shows the volume as it was before the damage, the plan says so (`the old data`): that is a kind of its own, not a failure.

**The kinds of proof** are in the plan's table. `label` and `volume numbers` change no file. `nothing there`: the driver shows an empty root. `linux-choice.tsv` names the
cases where another reader or the specification reads the form otherwise; they are not counted as proven.
`no time`: the reader gives no time where the driver gives one; nothing wrong is shown, so it is not counted.
A broken image is judged object by object: `gate` is also a folder or a file that the driver refuses, `the old data` means that all it shows there stood there before the damage.
A refusal of what is broken is sound, so a broken form that only a stricter reader shows counts as Linux's choice, not as proven.
A mistake that refuses a volume for a field no reader needs counts only when the case or its source names a reason to check it: any unread field could be "proven" so.
A reader that lacks a whole FAT type has no sibling in the other type.

**A valid case needs a sibling**: a volume with the same structure and without the case's value, which the same wrong reader reads right (`siblings.tsv`). Without one it may fail
on everything, and the plan counts `no sibling`, not a proof. A refusal must come from the mistake. Where the right reader has the same check, a careless one may lack it, so the script leaves
the check out and says what is then shown; `the same` proves nothing. A volume that the format allows and Linux refuses has no wrong reader.
Its reference is `refused-trees.tsv`. A changed field needs a volume that is laid out for it: with another sector or cluster size, the FAT, the root and the files must lie
where a reader that accepts the value looks for them.

**The label** is no word of the driver's: it shows none. The view holds what fatlabel, mlabel and blkid say of the mounted device (`labels.py`); two of the three must
agree with `fatread.py`. All three take the root's entry alone: a label in the boot sector only is none.
What fatlabel says of FSInfo or the backup boot sector on its standard output is no label; `labels.py` cuts it off.

**The repair's word.** "Fixed" is not enough: `fix-no-loss` when the views before and after are the same for the case, `fix-discards-data` when not. The
engine compares the volume record too: the serial number and the labels that the three tools show, not the free counts. A new name in a folder that the driver refused
is no loss when `mdir` lists it in the damaged image (`dump_paths`).

**What the driver does that a reader's author may not expect**

- It begins to give out clusters at 3. Cluster 2 of a FAT12 or FAT16 volume stays free until the search comes round.
- It never reads the second FAT, the backup boot sector or the label, and mounts a volume marked dirty.
- A chain is followed only as far as the file's size: a wrong link behind that is not seen. A bad mark ends a chain like an end mark.
- FAT32 with root cluster 0 mounts with an empty root. A file with a size and no first cluster reads as zeros.
- A folder with fewer than two folder entries (`.` and `..`) does not open. `..` itself is not looked at.
- Of two entries with one name the first opens. A listed name with a slash, or an empty one, ends the listing with an error.
- The free count of FSInfo is used only with the mount option `usefree`.
