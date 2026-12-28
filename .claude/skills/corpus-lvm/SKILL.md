---
name: corpus-lvm
description: The LVM2 catalog's own scripts and guidance for the disk format conformance corpus - the source plug-in, the anchor and invariant extractors, and the Phase 2 plug-in, tally, raw-disk reader and field editor. Use this with corpus-discover, corpus-invariants or corpus-build whenever the format is LVM2 - to build, observe, tally or regenerate an lvm fixture, edit PV labels, metadata text or the metadata of a device-mapper target (raid, thin, cache, writecache, integrity, mirror, snapshot, VDO), read or change an lvm case rule or fact, or read an lvm view, tally or dump.
---

# LVM2: the catalog's scripts and guidance

The shared skills say what to do for any format; this one holds what is LVM2's own. LVM1 is out. The tools are the rows of
`/opt/corpus/env-lvm.tsv` (lvm2, thin-provisioning-tools, vdo, linux) on the build machine of corpus-host-setup.

## Scripts

| Script | What it does |
|---|---|
| `scripts/phase2.py` | The plug-in of the Phase 2 engine: opening, the view, the reader's word per case, the dump, the second oracle, the checkers, the kernel-log rule |
| `scripts/lvmctl.py` | `open [--ro] [--only NAME]`, `close`: activates what comes up and exits 0 when single LVs do not |
| `scripts/ops.py` | `$OPS` in a design's VM step: `wait-sync VG/LV`, `read`, `write`, `fill`, `compressible`, `discard` ranges of an LV with O_DIRECT; `promote VG/LV N RANGES` reads until a cache holds N blocks; `fails CODE lvm2-VERSION PROGRAM ...` for a command meant to fail |
| `scripts/lvmedit.py` | `$LVMEDIT` in a host step: edits by structure name, checksums made right again (its header lists the forms) |
| `scripts/etc/lvm.conf` | The private configuration: only `/dev/vd*`, no devices file, no udev, no backups. Set through `LVM_SYSTEM_DIR` in every command |
| `scripts/make-registry.py` | Writes the view keys of `catalog/lvm/rules.md` section 8 |
| `scripts/make-kernel-log.py`, `make-report-fields.py` | Write `etc/kernel-log.tsv` and `etc/report-fields.tsv` from the pinned sources |
| `scripts/plan.py` | Writes `catalog/lvm/fixture-plan.md` and `.tsv`; the tags per case (own group, own fixture, left out) are in `scripts/etc/plan-tags.tsv` |
| `scripts/make-designs.py` | Writes the designs from the recipes in `scripts/etc/recipes/` (its header has the syntax). `--check` lists the cases whose record or rule changed since; `--adopt FACTS SLUG` adds planned cases that a dry run already holds |
| `scripts/sector-4k.py` | Gives a stored VHDX logical sectors of 4096 bytes, which qemu-img cannot write. For `lvm-label-4k-sectors`: after the build, then the hash and size in the manifest again |
| `scripts/try-design.py` | Dry run of designs on scratch disks, no build: each case's rule must hold after its steps, on its own volume, and not before its edit |
| `scripts/etc/recipes/leave.tsv` | Cases that no recipe takes yet, with the reason (their record is expected to change) |
| `scripts/etc/old/lvm.conf` | The configuration of older lvm2 releases (`writers`) |
| `scripts/listing.py` | The whole listing of an image set from its raw disks, by our own code, with single checks left out (`SLUG:SEG-032`): the values of a `lenient` answer for a group that Linux refuses. `--check` compares with the observed listings |
| `scripts/check-rules.py` | Case rules that hold without the case's form, that are equal, or that hold on one form of several without saying so |
| `tools/corpus/common/lvmdisk.py` | LVM2 on raw disks, read by our own code: labels, areas, text, the content of an LV, every target's metadata |
| `tools/corpus/common/tally_lvm.py` | The tally part: facts from `lvmdisk.py` only |

`plan.py`, `check-rules.py`, `make-registry.py` and `tests/proofs.py words` take `--catalog DIR`, to run against another copy of the catalog.

## Building a fixture

`catalog/lvm/designs/<slug>.json`, built in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`.

- **From a recipe.** Write `scripts/etc/recipes/<slug>.txt`, run `make-designs.py <slug>`, dry-run it with `try-design.py <slug>`, then
  build. After a change of the catalog, `make-designs.py --check` names the designs to look at.
- **Keep refused volumes apart.** Most kernel lines name no volume, so an image with a volume that the kernel refuses holds no sound
  volume whose silence matters: with every case refused, `"refuses": true` expects the lines. An edit that nobody has seen read goes
  to an `unsettled` image; after its first run a tag in `etc/plan-tags.tsv` moves it.
- **Disks.** The first PV is the image; each other PV is an entry of `configuration.devices` with role `pv`. Steps name them `$DEV`,
  `$DEV1`, ... in the VM and `$IMG`, `$IMG1`, ... on the host. The first steps are the `pvcreate` and `vgcreate`.
- **Names.** Name an LV or a VG after its case, in small letters without `LVM-`: `snap-014`. A case that needs several volumes adds a
  suffix after a dot (`snap-014.origin`). The reader's word and the checker's word of a case are taken from the volumes so named. A
  case with no volume of its own gets the reader's word of every LV of the disks and the checker's of the object its tally rule holds on:
  give each case its own wherever one volume is damaged (`check-rules.py` asks for it when the design says `refuses`). A form that stops a
  whole group from reading therefore needs a VG, or a fixture, of its own.
- **Pin** the PV UUIDs: `pvcreate --norestorefile --uuid 000000-0000-0000-0000-0000-0000-00000N`. lvm2 has no option for the VG's and
  the LVs' UUIDs or the times, so those differ between builds.
- **Wait** for every mirror and raid LV with `$OPS wait-sync` before the next step, or the image depends on timing.
- **Fill** each LV with `$CONTENT write /dev/VG/LV ... --identity /VG/LV`: stripes, copies and parity only show in distinct data.
- A cachevol's fast LV is created inactive (`-an -Zn`). New data of a writeback cache goes to the cache only once its blocks are
  promoted. How many reads or writes that takes depends on timing: `$OPS promote VG/LV N RANGES` waits for it.
- Keep an image small: the store holds whole 1 MiB blocks and 8 MiB more per disk. One PV unless the case needs more, `group main 0 -s 64k`
  with LVs of 512 KiB to 1 MiB, content at the ends of an LV only (`lv`, `raid`), and `map` instead of `fill` for a thin volume that must be
  mapped whole. `try-design.py` prints the size to expect. A dm-integrity journal and a VDO pool cost several MiB each.
- After a write to a raid LV, `sleep 2` before a command that reloads it: md marks the array clean a moment later, and a reload in between
  logs "bitmap file is out of date" and starts a full recovery.
- A **field edit** is a host step after the VM steps: `$LVMEDIT $IMG $IMG1 -- 'text:main:seqno = 5 => seqno = 9'`. The images are given
  in their order and all of them, since a structure on an LV is found through the text. Bytes of a raid1 or raid5 LV are edited on
  the image sub-LV (`main/lv_rimage_0`).
- New data that must stay dirty in a writeback cache: promote the blocks, send `dmsetup message NAME 0 migration_threshold 0`, write
  again. Otherwise the kernel writes them back as soon as the cache is idle.
- An **older release** makes the volumes when the design has `"writers": {"lvm2": "2.02.177"}`; its texts differ in every commit, so count
  the commits.
- Mark a design with a volume or a group that cannot open `"refuses": true`.

## Broken forms

`etc/breaks.txt` has a block per broken form (`LVM-INV-...`), `make-designs.py --breaks` writes the designs, and `catalog/lvm/break-forms.tsv` with a
row per break of the catalog: template, proof, built or not, whether the recipe is the catalog's or `own`, and for those that get no image
(`etc/retire.tsv`) the reason and what covers the field. **Every count comes from that table.** `probe-breaks.py` runs the readers on the edited base
before anything is built, and `drive-breaks.py` compares the right reader with the driver. The templates, in the order to try them:

- `second-copy`: a spare is good (a label in another sector, the other metadata area); a reader without the check takes the broken, newer one.
- `misdirected`: a number leads to other, visible data. `stale-checksum`: a field that moves reads is changed, its checksum is left.
- `contradiction`: a count, size, position or state is wrong under a right checksum, and the rest of the volume contradicts it. A reader that takes
  the value as it stands gets the other data that lies where it leads; the driver compares, and refuses or takes the other value.
- `gate`: a version, kind, magic, feature or unknown type. `refusal`: any other break. A form where a reader that goes
  on gets the right data, or fails like the driver, gets no image, unless a reader with one other plausible mistake goes wrong there.

A wrong reader is the right one minus one check, and `SAME` in `wrong.py` names the checks that find the same fault from another side. `RULED` has the
readers that also make one named mistake over the broken field (`no-tags`, `by-dirty`): name the mistake before the probe, one per form. A reader that uses
the damaged field where the right one has a constant (`own-stride`, `own-room`) is the first to try. Plant nothing over sound data beside the break: one fault per form.

`against-linux.py` compares the right reader with what the driver read, on every image, valid ones too. `catalog/lvm/linux-differs.tsv` holds the known
differences with their reasons; any other, and a line that no longer holds, fails. Run it after each change of `lvmcheck.py` or `lvmdisk.py`.

`word-differs.py` holds `catalog/lvm/word-differs.tsv` against the observations: every word that differs from its record stands there with who is right and why.

## Reading the results

- A **view** line is an LV (`/vg/lv`), a group (`/vg`) or a PV (`/@pvN`); rules.md section 8 has the keys. The view opens linear,
  striped, mirror, raid and snapshot LVs read-only. The kernel refuses that for thin, cache, writecache, integrity and VDO, which
  open read-write. Every run works on copies; the stored image is the one from before.
- The **second oracle** compares the driver with `lvmdisk.py`, with the SHA-256 of each LV up to 1 GiB. `lvm:lv.sha256_none` in the
  tally says why an LV has no second hash.
- The **checker state** of the fixture counts every run. A case's own word comes from the runs on its layer only (`case_state`): `pvck`
  and `vgck` for its disks and group, `thin_check`, `cache_check` (cache pools and cachevols) and `vdoaudit` for its pool. RAID,
  integrity, writecache, mirror and old-snapshot metadata has no checker, so those cases have no word. `clean`: `pvck`, `vgck`, `thin_check`, `cache_check` and
  `vdoaudit` exit 0, also when they print a CHECK or WARNING line (rules.md section 3). `thin_check` and `cache_check` exit
  64 on an error and pass on `needs_check`, which only `--auto-repair` clears: that run belongs to the check. lvm2 itself has the tools clear the flag before it opens a pool
  (`lib/config/defaults.h:110` and `:140`), so a flagged pool reads as sound and the kernel never sees the flag. `fixed`: the repairs
  leave nothing. `pvck --repair` always needs `--file`; `vdoforcerebuild` takes a volume only after `vdoreadonly`.
- `scripts/tests/proofs.py` holds the predicted verdict of sound and broken images (`verdicts`), of the kernel lines and case layers
  (`words`), of a case read alone (`reader`) and of `lvmedit.py` (`edits`); run the one that fits after a change.
- A **case rule** is an expression over facts of one object. An LV has one object per segment (`/vg/lv`, then `/vg/lv#2`, ...),
  and a zero counts as present: write `x>0` for a count. Facts under `lvm:set.` say what the whole image holds, for a case that needs
  several forms side by side. A rule with ` | ` says in its note whether the alternatives are the `same` form or `partial`. Run
  `check-rules.py` after a change.
