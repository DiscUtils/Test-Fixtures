---
name: corpus-partitions
description: The partition table catalog's own scripts and guidance for the disk format conformance corpus - MBR with extended and logical partitions, GPT, the Apple partition map. Use this with corpus-discover, corpus-build or corpus-consume whenever the target is partitions, MBR, EBR, GPT, a protective or hybrid MBR, APM, sfdisk, sgdisk, parted or pdisk.
---

# Partition tables: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is this target's own. The catalog is `catalog/partitions/` on branch
`corpus-partitions`; its rules are `catalog/partitions/rules.md`.

## Sources

`catalog/partitions/sources.json`. GPT is defined by `uefi-spec` 2.11 (chapter 5), Intel's EFI 1.10
specification only for what older disks hold. `uefi.org` gives scripts a browser check: a newer version comes from the user as a PDF, made to text with
`pdftotext -layout`. MBR has no standard. APM is Apple's *Inside Macintosh* and Apple's code.
The git caches have no file contents of old commits: set `GIT_NO_LAZY_FETCH=1` before `git log -S` and the like.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | The constants the shared tools load; its tag patterns are not yet checked |
| `anchors/struct_fields.py`, `lists.py`, `tool_options.py` | The anchor lists: struct fields; constants and specification sentences; options of every tool |
| `make-keys.py`, `make-locators.py` | `catalog/partitions/keys.tsv` and `locators.tsv` from the lists |
| `build-tools.sh`, `pdisk.patch` | Builds util-linux, gptfdisk, parted and pdisk under `~/corpus-partitions/` in WSL; installs nothing |
| `install-tools.sh` | Puts the built tools, GRUB's and 7-Zip under `/opt/corpus/tools` and writes `env-partitions.tsv` |
| `phase2.py`, `openpart.py` | The plug-in of the build engine: host steps `$FEED` and `$PARTEDIT`, the view through the kernel's partition devices |
| `feed.py`, `partedit.py` | A writer with its commands on standard input; the field editor, which corrects the CRCs of a GPT |
| `make-designs.py` | Every design, from one table in it: what was asked for (`listing`), never what a reader said. `--check` writes nothing; `registry`: rules.md section 8 |
| `partread.py`, `mistakes.py` | The catalog's own reader with its switchable mistakes, for the tally and the wrong-reader proofs; it confirms nothing |
| `readers.py`, `readvm.py` | `catalog/partitions/readers.tsv`: what each program that is not ours makes of each image. An image is finished when Linux and one more confirm it. The programs are named at its top; `install-tools.sh` installs them |

## Building

In WSL as root, from the repository root, with `</dev/null` in a loop (the VM reads standard input): `make-designs.py`, then
`bash tools/corpus/phase2/build-design.sh <slug>`, `readers.py <slug>`, `mistakes.py <slug>`. Then `expect.py images/partitions`: `mistakes.py` writes proof-kinds.tsv for it, and a list that is not Linux's needs its row in linux-differs.tsv.

- A case needs its row in `tally-rules.tsv`, in `WRONG` of `mistakes.py` and its design in `make-designs.py`.
- A rule that the disk breaks is the fact `partitions:check.broken~<case>`; `partread.py` names the case where it reports the fault.
- `readers.py` and `mistakes.py` take from the class in an image's name whether it is broken; `readers.is_strict` says where a strict reader may refuse the table.
- Give every partition its GUID in the design: a random one cannot be compared.

## Facts for commands

- All tools write to a plain file. 4096-byte sectors on a file: `sfdisk --sector-size 4096`; `PARTED_SECTOR_SIZE=4096 parted`; `sgdisk` has no such option.
- `sfdisk --verify` and `sgdisk -v` exit 0 on a damaged GPT: read their text, not the exit code.
- `pdisk` writes a wrong block size for 4096-byte blocks and does not list what it wrote.
- Without the kernel parameter `gpt`, Linux does not use a backup GPT.
