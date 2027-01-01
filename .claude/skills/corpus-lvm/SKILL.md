---
name: corpus-lvm
description: The LVM2 catalog's own scripts and guidance for the disk format conformance corpus - the source plug-in, the list extractors, and the engine plug-in, tally, raw-disk reader and field editor. Use this with corpus-discover or corpus-build whenever the format is LVM2 - to build, observe, tally or regenerate an lvm fixture, edit PV labels, metadata text or the metadata of a device-mapper target (raid, thin, cache, writecache, integrity, mirror, snapshot, VDO), read or change an lvm tally rule or fact, or read an lvm view, tally or dump.
---

# LVM2: the catalog's scripts and guidance

The shared skills say what to do for any format; this one holds what is LVM2's own. LVM1 is out. The tools are the rows of
`/opt/corpus/env-lvm.tsv` (lvm2, thin-provisioning-tools, vdo, linux) on the build machine of corpus-host-setup.

## Names on the disks

An image keeps the volume names of the day it was built: `catalog/lvm/names.tsv` leads from a case to them, and `tally_lvm.py` (`disk_names`,
`old_rule`) does it for the scripts. A volume is named after its case in small letters without `LVM-` (`val-segment-001` for a new one; an
existing recipe or design gives the older `seg-001`). A case that needs several volumes adds a suffix after a dot or `_` (`snap-014.origin`).

The reader's and the checker's answer of a case are taken from the volumes so named. A case with no volume of its own gets the reader's of every LV
of the disks and the checker's of the object its tally rule holds on: give each case its own wherever one volume is damaged (`check-rules.py`
asks for it when the design says `refuses`). A form that stops a whole group from reading therefore needs a VG, or a fixture, of its own.

lvmcheck.py's checks have numbers of their own (`THIN-005`, `INTEG-037`), which `wrong.py`, `listing.py` and a claim such as `unchecked:INTEG-037` use.
They are no case names.

## Scripts

| Script | What it does |
|---|---|
| `scripts/phase2.py` | The engine's plug-in: opening, the view, the reader's answer per case, the dump, the second oracle, the checkers, the kernel-log rule |
| `scripts/lvmctl.py` | `open [--ro] [--only NAME]`, `close`: activates what comes up and exits 0 when single LVs do not |
| `scripts/ops.py` | `$OPS` in a design's VM step: `wait-sync VG/LV`, `read`, `write`, `fill`, `compressible`, `discard` ranges of an LV with O_DIRECT; `promote VG/LV N RANGES` reads until a cache holds N blocks; `fails CODE lvm2-VERSION PROGRAM ...` for a command meant to fail |
| `scripts/lvmedit.py` | `$LVMEDIT` in a host step: edits by structure name, checksums made right again (its header lists the forms) |
| `scripts/etc/lvm.conf`, `etc/old/lvm.conf` | The private configuration (only `/dev/vd*`, no devices file, no udev, no backups; set through `LVM_SYSTEM_DIR` in every command), and that of older lvm2 releases |
| `scripts/make-designs.py` | Writes the designs from `etc/recipes/` and `etc/breaks.txt` (its header has both syntaxes). `--check` writes nothing: it fails when a recipe or a break can not be made again or has other disks or commands than its design, and lists text differences and the cases whose record or rule changed since; `--adopt FACTS SLUG` adds planned cases that a dry run already holds |
| `scripts/try-design.py` | Dry run of designs on scratch disks, no build: each case's rule must hold after its steps, on its own volume, and not before its edit |
| `scripts/plan.py` | Writes `catalog/lvm/fixture-plan.md` and `.tsv`; the tags per case are in `etc/plan-tags.tsv` |
| `scripts/check-rules.py` | Tally rules that hold without the case's form, that are equal, or that hold on one form of several without saying so |
| `scripts/listing.py` | The whole listing of an image set from its raw disks, by our own code, with single checks left out (`SLUG:RULE`): the values of a `lenient` answer for a group that Linux refuses. `--check` compares with the observed listings |
| `scripts/sector-4k.py` | Gives a stored VHDX logical sectors of 4096 bytes, which qemu-img cannot write. For `lvm-val-label-003`: after the build, then the hash and size in the manifest again |
| `scripts/make-registry.py`, `make-kernel-log.py`, `make-report-fields.py` | Write the view keys of `catalog/lvm/rules.md` section 8, `etc/kernel-log.tsv` and `etc/report-fields.tsv` |
| `tools/corpus/common/lvmdisk.py`, `lvmcheck.py` | LVM2 on raw disks, read by our own code; `lvmcheck.py` also refuses what the driver refuses |
| `tools/corpus/common/tally_lvm.py` | The tally part: facts from `lvmdisk.py` only |

## Building a fixture

`catalog/lvm/designs/<slug>.json`, built in WSL as root from the repository root: `bash tools/corpus/phase2/build-design.sh <slug>`. Write
`etc/recipes/<slug>.txt`, run `make-designs.py <slug>`, dry-run it with `try-design.py <slug>`, then build. `etc/recipes/leave.tsv` names the cases
that no recipe takes, with the reason.

- **Keep refused volumes apart.** Most kernel lines name no volume, so an image with a volume that the kernel refuses holds no sound
  volume whose silence matters: with every case refused, `"refuses": true` expects the lines.
- **Disks.** The first PV is the image; each other PV is an entry of `configuration.devices` with role `pv`. Steps name them `$DEV`,
  `$DEV1`, ... in the VM and `$IMG`, `$IMG1`, ... on the host. The first steps are the `pvcreate` and `vgcreate`.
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

### Forms that need an older writer

| Writer | Cases |
|---|---|
| linux 3.10, 4.4, 4.8 | `LVM-VAL-THIN-029`; `LVM-VAL-RAID-036`; `LVM-VAL-RAID-049` |
| vdo 6.1, 6.2, 8.1 | `LVM-VAL-VDO-037`; `LVM-VAL-VDO-008` |
| lvm2 2.00.15 | `LVM-VAL-MDA-015`, `LVM-VAL-LV-017`, `LVM-VAL-LV-018`, `LVM-VAL-TEXT-010`, `LVM-VAL-PVHEADER-004` |
| lvm2 2.02.05, 2.02.111 | `LVM-VAL-MIRROR-007`; `LVM-VAL-CACHE-022` |
| lvm2 2.02.117, 2.02.171, 2.02.177 | `LVM-VAL-RAID-045`, `LVM-VAL-PVHEADER-005`; `LVM-VAL-RAID-050`; `LVM-VAL-VG-013` |
| lvm2 2.03.02, 2.03.05, 2.03.39 | `LVM-VAL-VDO-035`; `LVM-VAL-CACHE-023`; `LVM-VAL-VDO-036` |

`LVM-VAL-MDA-010` has no writer here: a big-endian host.

## Broken forms

`etc/breaks.txt` has a block per broken case that is edited on a shared base (`etc/bases/`); its edits are the case's entry of
`catalog/lvm/break-recipes.json`. `make-designs.py --breaks` writes the designs and `catalog/lvm/break-forms.tsv` (template, proof, built or not,
whether the recipe is the catalog's or `own`). `probe-breaks.py` runs the readers on the edited base before anything is built, and `drive-breaks.py`
compares the right reader with the driver. The templates, in the order to try them:

- `second-copy`: a spare is good (a label in another sector, the other metadata area); a reader without the check takes the broken, newer one.
- `misdirected`: a number leads to other, visible data. `stale-checksum`: a field that moves reads is changed, its checksum is left.
- `contradiction`: a count, size, position or state is wrong under a right checksum, and the rest of the volume contradicts it. A reader that takes
  the value as it stands gets the other data that lies where it leads; the driver compares, and refuses or takes the other value.
- `gate`: a version, kind, magic, feature or unknown type. `refusal`: any other break. A form where a reader that goes
  on gets the right data, or fails like the driver, is no case, unless a reader with one other plausible mistake goes wrong there.

A wrong reader is the right one minus one check, and `SAME` in `wrong.py` names the checks that find the same fault from another side. `RULED` has the
readers that also make one named mistake over the broken field (`no-tags`, `by-dirty`): name the mistake before the probe, one per form. A reader that uses
the damaged field where the right one has a constant (`own-stride`, `own-room`) is the first to try. Plant nothing over sound data beside the break: one fault per form.

`against-linux.py` compares the right reader with what the driver read, on every image, valid ones too. `catalog/lvm/linux-differs.tsv` holds the known
differences with their reasons; any other, and a line that no longer holds, fails. Run it after each change of `lvmcheck.py` or `lvmdisk.py`.

`word-differs.py` holds `catalog/lvm/word-differs.tsv` against the observations: every answer seen that differs from its record stands there with who
is right and why.

## Reading the results

- A **view** line is an LV (`/vg/lv`), a group (`/vg`) or a PV (`/@pvN`); rules.md section 8 has the keys. The view opens linear,
  striped, mirror, raid and snapshot LVs read-only. The kernel refuses that for thin, cache, writecache, integrity and VDO, which
  open read-write. Every run works on copies; the stored image is the one from before.
- The **second oracle** compares the driver with `lvmdisk.py`, with the SHA-256 of each LV up to 1 GiB. `lvm:lv.sha256_none` in the
  tally says why an LV has no second hash.
- The **checker state** of the fixture counts every run. A case's own answer comes from the runs on its layer only (`case_state`): `pvck`
  and `vgck` for its disks and group, `thin_check`, `cache_check` (cache pools and cachevols) and `vdoaudit` for its pool. RAID,
  integrity, writecache, mirror and old-snapshot metadata has no checker. `clean`: `pvck`, `vgck`, `thin_check`, `cache_check` and
  `vdoaudit` exit 0, also when they print a CHECK or WARNING line (rules.md section 3). `thin_check` and `cache_check` exit
  64 on an error and pass on `needs_check`, which only `--auto-repair` clears: that run belongs to the check. lvm2 itself has the tools clear the flag before it opens a pool
  (`lib/config/defaults.h:110` and `:140`), so a flagged pool reads as sound and the kernel never sees the flag. `fixed`: the repairs
  leave nothing. `pvck --repair` always needs `--file`; `vdoforcerebuild` takes a volume only after `vdoreadonly`.
- `scripts/tests/proofs.py` holds the predicted verdict of sound and broken images (`verdicts`), of the kernel lines and case layers
  (`words`), of a case read alone (`reader`) and of `lvmedit.py` (`edits`); run the one that fits after a change.
- A **tally rule** (`catalog/lvm/tally-rules.tsv`) is an expression over facts of one object. An LV has one object per segment (`/vg/lv`, then
  `/vg/lv#2`, ...), and a zero counts as present: write `x>0` for a count. Facts under `lvm:set.` say what the whole image holds, for a case that needs
  several forms side by side. A rule with ` | ` says in its note whether the alternatives are the `same` form or `partial`. Run
  `check-rules.py` after a change.
