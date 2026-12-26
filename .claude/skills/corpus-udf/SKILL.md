---
name: corpus-udf
description: The UDF catalog's own scripts and guidance for the disk format conformance corpus (OSTA UDF 1.02 to 2.60 over ECMA-167, one catalog) - the plug-in the common tools load, the anchor and invariant extractors, the keys and locators tables, the allow-list of build commands, and the Phase 2 part (engine plug-in, field editor, tally, fixture plan). Use this with corpus-discover, corpus-invariants, corpus-version-survey, corpus-audit or corpus-build whenever the format is UDF, ECMA-167, ISO 13346, udftools, mkudffs or fs/udf - to fetch UDF sources, rerun a UDF extractor, read or change a UDF key, locator or build rule, or build, edit, observe or tally a UDF fixture.
---

# UDF: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is UDF's own. The catalog is `catalog/udf/` on branch
`corpus-udf`. UDF revisions 1.02, 1.50, 2.00, 2.01, 2.50 and 2.60 are one catalog: the revision is a setting in `requires` and
`variants` where a writer option fixes it (`mkudffs:--udfrev`), otherwise a `prose` variant.

## Sources

`catalog/udf/sources.json`: Linux `fs/udf/` (the authority, class `reference-implementation`); udftools (`mkudffs`, `udflabel`,
`udfinfo`, `wrudf`); NetBSD `src` (kernel udf, `newfs_udf`, `makefs -t udf`, `fsck_udf`: an open writer of the 2.50 and 2.60
forms, pinned to a commit of the netbsd-10 branch because the GitHub mirror has no release tags); cdrkit `genisoimage` (an
`archive`); ECMA-167 (2nd and 3rd editions) and OSTA UDF 1.02 to 2.60 (`document`s, converted with `pdftotext -layout`). Fetch with
`tools/corpus/common/fetch-sources.sh --fs udf`; the documents and the tarball are downloaded once by a worker (standing approval).

## Scripts

- `scripts/plugin.py`: trees `linux`, `udftools`, `src` (conventions section 1).
- `scripts/anchors/`: the anchor extractors (corpus-discover step 2), installed as the units write them.

## Phase 2: building and reading a fixture

One command does the whole flow, in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`
(corpus-build). It needs `catalog/udf/designs/<slug>.json`. What is UDF's own:

| Part | What it is |
|---|---|
| `scripts/phase2.py` | The engine's plug-in: a read-only view, the kernel lines that count as problems, udfinfo's verdicts (`rules.md` section 3), the comparison of the driver's view with the tally, the registry of `rules.md` section 8 |
| `scripts/udfedit.py` | The field editor, the host step `$UDFEDIT $IMG COMMAND ...`. Its header lists the commands and how a place and a field are named |
| `scripts/ops.py` | Steps no common program does: a socket, truncate and write through one descriptor |
| `tools/corpus/common/tally_udf.py` | The facts, read from the disk's bytes. `catalog/udf/facts.md` lists them, `catalog/udf/case-rules.tsv` has the rule of each case |
| `scripts/make-plan.py` | Writes `catalog/udf/fixture-plan.tsv` and `.md` from the cases, the designs and `fixture-plan-overrides.tsv`. Run it after a catalog change, a renumbering or a new design; `--catalog DIR` plans from another branch's `cases.jsonl`. A case on a volume its record does not ask for (revision, block size, medium, writer) fails the plan; where a design holds one on purpose, an override `=` says why |
| `scripts/neighbour-rules.py` | Tries each edit case's rule beside its neighbours: on a model of the shared image with every other case's edits (`recordedits.py` reads them from the records) but not its own. `--verbose` names the cases it could not try. Run it after a change of the rules or the plan. The volumes nobody edited are `rule-check.py udf --make-plain`'s (the plug-in's `plain_volumes`); `catalog/udf/rule-ok.tsv` lists the forms a writer makes by itself |
| `scripts/make-designs.py` | Writes the designs of planned images from the plan and the build check's recipes (`recipesteps.py` runs a recipe and turns the bytes its edits change into editor commands), and keeps each case's steps in `catalog/udf/case-steps.json`. `write` a design, `stale` lists the designs whose records, rules or recipes changed since, `refresh` makes their steps again, `accept` says that steps written by hand still fit, `try` runs a design on a scratch copy (`trydesign.py`): every rule after the edits, none without them, and no wrong checksum (`udf:vol.wrong_checksums`) but in the tally's `CHECKSUM_CASES`. Try every design before its build |
| `catalog/udf/case-shows.tsv` | What a wrong reader returns, a line per case; `make-designs.py shows` puts it into the designs. Write the line with the case's steps. The third column names the reader that proves it; without one the line is judged only |
| `scripts/wrongreaders.py` | Readers with one mistake each. A named one that reads its case the same as the right reader stops `try` and the observation. Add a class there when a case needs another mistake. For a broken form it must also agree with the right one on the volume before the break: `--unbroken=DIR`, a folder that `try` fills with `CORPUS_UNBROKEN=DIR` set. Only what a user sees is compared (`seen`) |
| `scripts/breakreaders.py` | The same for the broken forms: a check that is left out, a check too many (`STRICT`, `ENTRY`), a reader that never comes back. The column `reader` of `break-shows.tsv` names them; `mark` says `too-strict` where Linux reads the broken form right and refusing it is the mistake, with a note where Linux is right only by luck or in part; `choice` where another sound reader does otherwise (the record's notes say so) or neither the standard nor Linux decides, which proves nothing; `judged` where Linux never opens the structure or shows no difference, so that only the standard speaks for the right reader (not counted as proven) |
| `scripts/word-differs.py` | Checks `catalog/udf/word-differs.tsv`: each observed word that its record does not state, with who is right and why |
| `scripts/break-readmes.py` | The readmes of the broken forms anew from the records, `break-shows.tsv` and `break-plan.tsv`: run it after each change of those; `--check` only compares |
| `scripts/against-linux.py` | The right reader, or with `--wrong` the named wrong ones, against the view Linux gave. `catalog/udf/linux-differs.tsv` holds the known differences with who is right; any other fails. Run it after each change of `Right`, before its proofs count |
| `scripts/stored.py` | The stored images, plain or `.vhdx.zst`, through the two scripts above, which read raw disks: each is unpacked, looked at and deleted. `--unpack DIR SLUG...` only unpacks. In WSL |
| `scripts/breaks.py` | `make-designs.py breaks`: the designs of the invariants' breaks from the build check's break files, with no step written by hand, and `catalog/udf/break-plan.tsv`: one image per break, first one break of each invariant (the one a reader can best get wrong), the rest a list. `try` checks each design byte for byte against the break file applied to the same volume, and a volume that was never mounted against the recipe's. A break that cannot be turned into steps is named in the plan with the reason |
| `scripts/tests/test_udf.py` | Tests of the editor, the verdicts and the tally; needs no virtual machine. Run it after a change to any of them |
| `scripts/tests/test_vm.py` | The reader words and the view on small sound and broken volumes, in the build VM. Run it after a change to `read_case`, `KERNEL_PROBLEMS` or the oracle |

**Formatting (mkudffs 2.3)**

- `--media-type` goes before `--udfrev`; mkudffs refuses the other order.
- `--uuid=<16 hex digits>` pins the identifier. Nothing pins the format time, so the recorded times differ between two builds.
- It writes type 1, sparable (`cdrw`, `dvdrw`, `--spartable`) and virtual (`cdr`, `bdr`, `--vat`) maps. It writes no metadata partition,
  not at 2.50 or 2.60 either. `designs/udf-2k-r250-metadata.json` builds one with the field editor; other metadata cases start from it.
- Its table on a write-once volume maps each block to itself, its root is empty, no sparing table replaces a packet, and both metadata files lie over
  the same blocks: a reader that ignores the structure reads the same. So `make-designs.py write` gives each readable volume with a virtual
  partition a file whose entry only the table finds (`udfedit.py vat-file`), a metadata case one in the root of the metadata partition (`meta-file`); a sparing case replaces packet 0x60, where the first root and
  file lie, by a blank or a filled spare one; a metadata case blanks what the reader must not use.
- Its blocks are zero before the driver writes: under an allocated, unrecorded extent goes a deleted or another file's data.
- Its VAT of UDF 1.50 lies in the entry behind an extended attribute, where the driver misreads it and refuses the volume.
  `designs/udf-2k-r150-cdr-vat-extent.json` moves the table into an extent, which the driver reads.
- The table of a virtual partition must be the last thing on the disk: give `--minblocks=<the disk's blocks>`, or `--new-file`.

**Block size.** The driver looks for the volume with the `bs=` of the mount; without it, with the device's logical block size and then the
double of it, up to 4096: a device with larger blocks than the volume's does not find it. A design names it (`"mount": ["bs=2048"]`), and the view mounts with the same `bs=`, `session=`, `anchor=` and `lastblock=`. The registry
key `udf:device_block_size` records the block size of the device the view used.

**Writing with the driver**

- Data is written in the ICB unless the mount has `noadinicb`; `shortad` and `longad` choose the descriptors. A step
  `mount -o remount,noadinicb,shortad $DEV $MOUNT` switches them, so that one image holds all three forms. `nostrict` goes last.
- `mknod` takes major and minor numbers up to 255 only (`old_valid_dev`).
- The driver mounts some volumes read-only only (a virtual or metadata partition, access type read-only or write-once, a minimum write
  revision it does not know). That is their normal state: the word is `read-only-only`, and `udf:write_allowed` is `no`. Such an
  image is made by mkudffs and the field editor alone (`"read_only": true` in the design). If the volume has `/cases`, each case of
  the design needs a folder there, or observe stops: it could not tell a lost folder from a state of the volume.

**Editing fields**

- `--tag` has no default: `crc`, `checksum`, `both` or `none`. The checksum covers the CRC field, so `crc` alone leaves a wrong
  checksum. A field changed with `none` leaves a wrong CRC and a right checksum.
- `main:NAME` and `reserve:NAME` edit one copy of a volume descriptor, `both:NAME` the two.
- Take blocks (`take PART:BLOCK:COUNT`) before a new structure is put into them, so that the bitmap and the integrity descriptor agree.
- `take` and `give` change the bitmap and the count of the partition map they name; they refuse a virtual or metadata one.
- An edit of the volume's own descriptors shares an image only with edits of other descriptors: `make-plan.py` sees to it by the place,
  and a design must keep to it.
- `show WHERE` prints a descriptor's place, tag state and fields.

**The reader's word** (`read_case`). The case is everything in its folder, read whole whatever the names. What goes wrong with it comes first: `error-on-access`, then `uses-redundant-copy`,
when the driver took the reserve sequence, then `read-only-only`, which stands in the case's `also` beside a worse word; it has a `warn-continue` beside it there when the kernel
log has a problem line; on a volume that opens read-write that line makes the word `warn-continue`. The view's `udf:write_allowed`,
which the observation keeps too, tells in every case whether the volume opens read-only only.

**The checker's word.** One run of `udfinfo` reads the whole volume, so `check` gives each of its warnings to the case that causes it, by
`catalog/udf/checker-lines.tsv`; the other cases are `no-change`. `make-designs.py try` writes that file: it checks the volume with each
case's edits alone. A warning that no single case causes fails the dry run: such cases need separate images (`fixture-plan-overrides.tsv`).
A warning that the file does not name stops the build.

**Holes.** The driver has no `SEEK_HOLE`, so the view's `content.holes` is always empty; `udf:fibmap` shows them.

**The checker.** udfinfo compares a tag's identifier and location and never its checksum or CRC: a volume with only those wrong is
`no-change`. It exits 1 only when it finds no recognition sequence or no anchor. A `Warning:` or `Error:` line is `report-only`.

**The tally**: `tally.py check-rules --fs udf` after a change of the rules, `tally.py facts-md --fs udf` after one of the vocabulary,
`tally.py image IMG --fs udf` for the facts of any raw image. A case with the rule `-` is not tallied; its note says why.
