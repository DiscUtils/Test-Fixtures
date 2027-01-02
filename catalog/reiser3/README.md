# ReiserFS catalog

## Format

ReiserFS version 3, disk formats 3.5 and 3.6 and volumes upgraded from one to the other. There is no specification: the authority is the Linux driver, Linux 6.12 (the last release with it) for format 3.6 and the older drivers
for what 6.12 refuses. `reiserfsprogs` supplies the official tools and the checker, `reiserfsck`. Each case in `cases.jsonl` is one form on the disk that a reader meets. This target is called `reiser3`, because Reiser4 is
another format, which is not here.

The disks were built under the name `reiserfs`, which their case folders still have (`/cases/REISERFS-...`); `names.tsv` translates.

## Current as of

As `sources.json` pins them: Linux v6.12, 2.4.37.11, the driver 3.5.34 for Linux 2.2.19, and reiserfsprogs v3.6.27.

## State

Every case has an image in `images/reiser3/`, a listing by a Linux driver, and a wrong reader that gets it wrong. Every case has one class, which its ID names (`REISER3-<CLASS>-<AREA>-<NNN>`): `VAL` valid, `DMG` damage by a named cause,
`GRD` guard against a value that a reader must not trust, `CHK` check of a magic, version, type or sum. Forms that are no cases stand in `candidates.tsv`, as text in `not-covered.md`.

## Known gaps

- Guards only where something really leaves the state: a block written to the wrong place, or a value that a program is known to have written wrongly (and the one hostile name). Impossible numbers and hand-made loops are candidates.
- Some forms are read by one Linux driver only: names above 255 bytes by 2.2.19, hash code 0 by 2.4.37.11, a log on a device with number 0 by 2.6.20, blocks of 8192 bytes and folded sums by Linux 6.12 for ARM with 64 KiB pages.
  `expect.tsv` has their answers. GRUB and libreiserfs confirm the long names, the hash code and the block size.
- Attributes, access lists and the search for a log without its header have only Linux drivers as readers (`gaps.tsv`).
- A bitmap count of 0 needs a volume too large for our containers.

## For the next phase

- 3.6 volumes are listed by Linux 6.12, 3.5 and upgraded ones by 5.10: later versions refuse folders with short names.
- The recipe in a record is for a disk of its own. The images hold several cases each, with generated file contents; what was done stands in the build record, what has to be read in the manifest.
- Scripts and advice: `.claude/skills/corpus-reiser3/`.

## Features

- `SUPER`: superblock: place, magic, version, block size, hash code, state, label; upgrade from 3.5.
- `TREE`: internal nodes and leaves of the tree, item heads, keys in both forms.
- `STAT`: stat data items, old and new: size, mode, owner, times, links, attributes.
- `DIR`: directory items and their entries, order by hash, generation numbers.
- `NAME`: bytes and length of names, and the three hash functions.
- `FILE`: indirect items: block pointers, holes, large files.
- `TAIL`: direct items of files: small files, tails, conversion in both directions.
- `SYMLINK`: symlink targets.
- `SPECIAL`: device nodes, FIFOs and sockets.
- `XATTR`: extended attributes as files in the hidden folder .reiserfs_priv.
- `ACL`: POSIX ACL value in an attribute.
- `JOURNAL`: journal, its place and its replay.

## See also

- [`rules.md`](rules.md): the scope and the rulings of this set; [`causes.md`](causes.md): the states that known causes leave; [`variation.tsv`](variation.tsv): what varies, per object.
- [Case rules](../../.claude/skills/_shared/case-rules.md), [record format](../../.claude/skills/_shared/record-format.md).
