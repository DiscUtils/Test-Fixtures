# runcheck

Applies the breaks of LVM2 invariants to copies of base images, runs reader and checker on the unbroken and edited copy.

    wsl -d Ubuntu -u root -- sh -c 'cd <this folder> && nice -n 19 python3 -B runcheck.py DATA.jsonl... --out DIR'

Options: `--only ID[.n],..`, `--timeout S` (per experiment, 90), `--mem 3G`, `--keep`, `--tools` (a checkout of corpus-lvm, default this one, read only),
`--bases`, `--work` (`/var/tmp/lvm-runs/harness`, deleted at the end). `--selftest` needs no VM. Every boot waits for
`/var/tmp/lvm-vm.lock`: start it in the background.

Each result names the editor (`editor`: commit and the git blobs of `lvmedit.py` and `lvmdisk.py`). For a full run pass `--tools` a
pinned copy: `git archive <commit> .claude/skills/corpus-lvm/scripts tools/corpus/common | tar -x -C DIR`, the full commit in
`DIR/COMMIT`; without that file the commit reads "not pinned".

## Data file: one JSON object per line per broken state

`id`, `n` (element of `break`), `base` (name in `bases.json`), `edits`, `checksum` (`recompute`; `stale`/`leave-stale`/`none`
leave them), `expect` (the record's `expected`), `note`; optional `steps`, `timeout` (s), `conf` (extra lvm.conf text).
`edits`: lvmedit EDIT strings, `{"sh": ...}` (host; `$IMG $IMG1`), `{"py": ...}` (host; `lv(name)`, `edit(str)`, `stack()`,
`disks`, `struct`, `ld`). Every edit set must change bytes; an edit that writes what is there already fails the experiment.

Example:

    {"id":"LVM-INV-LV-001","n":0,"base":"linear","checksum":"recompute","note":"","edits":["text:vg/logical_volumes/lv0: segment_count = 1 => segment_count = 2"],"expect":{"reader":[{"path":"attach","action":"refuses"}],"checker":[{"tool":"vgck","action":"report-only"}]}}

## Actions (default: scan, attach, status, read, [write], check)

`scan`; `attach[:VG/LV]` (all LVs if none); `read[:VG/LV]` (base `lv`; errno, first differing offset from the base run, 256 MiB
at most); `write[:VG/LV[@OFF]]` (4 KiB, read back); `status`; `deactivate`; `sh:CMD` (guest; `$D1..`, `$L $TP $VD $E`);
`repair:CMD` (guest, on the edited copy; put it after `check`); `check[:pvck|vgck|thin|cache|vdo]` (deactivates; default: the
tools in `expect.checker`, else by the id's area; raid, integrity, writecache, snapshot, mirror have none).
Each step records rc, output, kernel log (all and warning level), dmsetup status and read-only devices.

## Bases (`bases.json`)

`disks` (sparse sizes), `lv`, `case` (the catalog case the image is like, `-` for none), `script` (guest sh, `$D1..`): linear, label3, striped, thin, raid1, cache, writecache,
integrity, snapshot, mirror, vdo. Add one there; names in edits (`vg/r`, `vg/fast_cvol`) must be the base's.
Not there yet: raid4/5/6/10, cachevol cache, external origin, two metadata areas, older writers.

## Output

`DIR/<data>.results.jsonl` (edit log, bytes read back, steps, disks changed, `suggest`), `DIR/base.jsonl`, `DIR/diff.tsv`.
A suggestion is a lead, never a verdict. Weak spots: an LV that the base has and the edited copy lacks reads as `refuses`
even when `vgchange` exits 0; data that differs stays `not-detected` with `data differs at N`; `uses-redundant-copy` is never
suggested; info-level kernel lines only show after `|| kernel:` in the diff. Without `checker` in `expect` none is compared.

## What lvmedit cannot do

Places found by chasing pointers (btree nodes, space maps, VDO block map and journals, UDS index): a `py` step. Moving a
sector: `py`. Bytes of a mirrored or raid LV: name the sub-LV. A text larger than the free ring. No missing-disk switch:
damage the label (last). Its `lvmdisk.Disk` reads through a buffer, so a checksum made right after a write used old bytes
(mda header after a text or mda edit); runcheck runs it unbuffered. Do not call `lvmedit.py` directly for such edits.

## Time

About 8 s per experiment or base run plus one boot (pilot: 34 runs in 300 s). Bases are made once per batch: 11 in about
4 to 11 min, mostly lock wait and VDO. A hang or panic costs that experiment and one reboot.

## The recipes that ran

`catalog/lvm/break-recipes.json` holds, for every live break that can be made here, the last data line that ran (a JSON array, one line
each; the fields of a data line without `expect`, plus `run`: `ok`, or how the guest ended). To run some again, write the wanted objects
to a `.jsonl` file, one per line. They need the editor of commit `b0980248` or later. `catalog/lvm/break-order.tsv` says which break of a rule
is the first choice (`first`), which others are really different failures (`different`) and which are not worth an image (`variant`);
a rule with one break has no row. Three recipes hang or crash the guest: LVM-INV-INTEG-059/0, LVM-INV-THIN-022/0 and LVM-INV-VDO-114/1.
A base may name `sector` (the loops' logical block size), and `conf` lines that start `global/` go into the one `global` section.

A recipe with an `image` key is the image builder's own: `base` is one of its bases (`etc/bases/` beside this folder on the builder's
branch), and its `py` edits use the builder's helpers, so runcheck does not run it. It replaced the recipe that ran here before; the
older one is in the history of `break-recipes.json`.
