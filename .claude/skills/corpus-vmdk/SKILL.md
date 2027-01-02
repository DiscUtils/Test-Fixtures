---
name: corpus-vmdk
description: What is special about the VMDK set of the disk format conformance corpus - how its images are made, read by other programs, and finished. Use this when building, changing or rebuilding a vmdk fixture, or when an area unit builds the cases of its area.
---

# VMDK set
Rules: `catalog/vmdk/rules.md`. One command, on Windows, takes fixtures from their designs to checked manifests: `python scripts/fixture.py SLUG ...` (no slug: all). It runs:

| Script | Where | What it does |
|---|---|---|
| `build.py WORK [SLUG]` | WSL | the writer's steps with qemu-img, qemu-io, vmdk-convert, then the edits; the design's `check`; the finished files in WORK/out |
| `readers.py WORK [SLUG]` | WSL | qemu-img, qemu-io, qemu-img check, libvmdk, 7-Zip on fresh copies, against the design |
| `finish.py WORK [SLUG]` | Windows | image store, sidecars, the fixture's rows of `readers.tsv` and `expect.tsv` |
| `mistakes.py WORK [SLUG]` | Windows | each wrong reader must differ from every accepted answer, and be right without the edit: `proof-kinds.tsv` |
| `tools/corpus/common/` | Windows | checklist, expect, lint-fixture, verify-manifest |

Designs, form checks and wrong readers are in `scripts/areas/<AREA>.py`, one module for each area, loaded by name. `designs.py` is the framework; its first lines list every step
and option. `areas/STREAM.py` has an example of nearly all of them.

- **Expected content comes from the design**, never from a reader.
- **Rows go in per fixture under a lock.** There are no part files and no join step: `finish.py` and `mistakes.py` replace the rows of the named fixtures in the catalog files and keep the
  others. Any number of units may run `fixture.py` at once; a run that has to wait prints `waiting for ...`.
- **A base is kept** once made, since each writer draws a new CID. When its steps change, `build.py` stops and names the folder and the `.json` in WORK/made to remove.
- **qemu is the writer and one of the readers.** Only libvmdk and 7-Zip are of another origin.
- **No VMware program has read a disk.** `rules.md` section 1 says when a case may stand without one. A case that waits for VMware is a candidate ("waits for VMware"); its record, rows,
  manifest and sidecars are in `.corpus-work/vmdk/held/`, its images in the store, its design in `scripts/areas/`. `designs.py` passes over a case that is not in `cases.jsonl`, so putting
  the record back brings the fixture back.
- **`fixture.py --remove` deletes the stored images.** To hold a case, add it to `held/reasons.tsv` and run `.corpus-work/vmdk/tools/hold.py`, which leaves the store alone.
- **A refusal of the sound disk is no witness.** `finish.py` (`blind`) marks the rows of a reader that refuses every disk of the kind.

## Bulk, one area unit

**You write** `scripts/areas/<AREA>.py`, your unit folder, and lines at the end of `.corpus-work/vmdk/vmware-jobs.md`. The tools write the sidecars and the catalog files. You do not edit
another area's module, the other scripts, a catalog file or a sidecar: what you want changed there goes into your summary.

1. **Plan.** List your area's cases. Valid forms share a topic fixture, `vmdk-val-<topic>`. Each broken case has a fixture of its own whose slug is the case ID in lower case; the linter
   wants that. If another area's fixture already holds your valid form as it is, add the case with `also(slug, cases, check, mistakes)` in your module, and then run that fixture once.
2. **Design** with `base` and `fix`. Take the route from the record. `check` asserts the form in the finished bytes, with the functions of `forms.py`.
3. **Mistakes.** Each case names at least one wrong reader that does what the record's `mistake` says: switches that `diskread.py` has (`KNOWN`), or your own with
   `reader_mistake(name, Sparse=Mixin, Flat=Mixin, Disk=Mixin)`. A mixin's method calls `super()` and changes one thing. Your switch names start with your area's name.
4. **Run** `python scripts/fixture.py SLUG`, one fixture at a time while you design. It is done when it ends with `0 problem(s)`, `0 fields not derived` and `0 with problems`, and when you
   have read the line of each outside reader and can say why it differs, where it does.
5. **At the end** run `python scripts/fixture.py` with all your slugs, and `fixture.py --check` (the whole set, nothing built) when no other unit is at work.
6. **Summary:** per case the readers that confirmed it, or `writer only`; cases that wait and why; findings for records; wanted changes.

`python scripts/records.py SLUG ...` prints how the record's `shows`, `still_reads`, `fails` and `lenient_answer` should read for the built image, without the example's byte values. The
sidecars have these sentences already. `--write` puts them into `cases.jsonl`: the orchestrator's step, not yours. Where a sentence does not fit the image, give `say` in the design.

| The right answer | In `fix` |
|---|---|
| the disk reads | `disk` |
| it is refused, nothing else is right | `disk` is `None` |
| it is refused, or read as listed (errors included) | `disk`, `refuses=True` |
| some ranges give an error, the rest reads | `disk` with `err` |
| so, or the ranges read in one other way | also `lenient`, `lenient_by` |
| it reads, or a reader may refuse it | `disk`, `may_refuse="why"` |
| a range has no right value | `skip` on the disk; say so in the summary |
| a file is missing | name it in `gone`, not in `files` |
| a file is cut short | `edit` returns `[forms.cut(...)]` |

- **Error for a range, or refuse the whole disk.** The manifest has no form for this pair; use `refuses=True` with the listing. `expect` then reports one field not derived (`result`: refuses, and
  the record says error-on-access). That one line is known: name the case in your summary and go on.
- **A broken fixture needs `before`**, the disk without the edit, so that each wrong reader is shown to be right there.
- What only VMware can answer goes to `.corpus-work/vmdk/vmware-jobs.md`: case, question, exact command, what to look at.

**Seen with these programs**

- qemu-img counts an extent twice when an empty line stands right before its line. In a descriptor written by hand, put `# Extent description` between the empty line and the first extent.
- qemu-img passes over a `ZERO` extent line, so the disk is shorter than it should be.
- qemu-img shows zeros, without an error, where a flat file is too short.
- vmdkmount refuses every `monolithicFlat` disk ("Unsupported disk type"); it reads `twoGbMaxExtentFlat`.
- 7-Zip opens no child disk, and no stream without markers before its tables, which is what qemu-img and vmdk-convert write.
- A 2 GiB flat extent takes about a minute and holds the lock for most of it. Use small extents in a descriptor written by hand where the case allows it.
- Keep a base under 1 GiB of real data; `build.py` stops above that.
