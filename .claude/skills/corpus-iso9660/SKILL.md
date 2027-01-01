---
name: corpus-iso9660
description: What is particular to the ISO 9660 conformance corpus (Joliet, Rock Ridge, multi-session and El Torito included) - its sources, scripts and pitfalls. Use beside the corpus-* phase skills whenever the iso9660 catalog or its fixtures are worked on.
---

# Corpus for ISO 9660

Use beside `corpus-pipeline` and the phase skills. The state is in `catalog/iso9660/README.md`, the scope and rulings in `catalog/iso9660/rules.md`.

A folder inside an image has the name that its case had when the image was built, without target and dashes (`/FILE004`); `tally_iso9660.py` reads the names from `catalog/iso9660/names.tsv`.

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py` | The git trees and their release tags, for the common tools |
| `anchors/struct_fields.py`, `spec_layout.py`, `values.py` | The on-disk lists: fields with offsets, the standard's layout tables and "shall" sentences, stored constants |
| `anchors/ext_spec.py` | Field layout and "shall" rules of SUSP, Rock Ridge and El Torito |
| `anchors/tool_options.py`, `mount_options.py` | The recipe lists |
| `make-keys.py`, `make-locators.py` | `keys.tsv` and `locators.tsv` from the lists |
| `isoparse.py` | A small ISO 9660 and SUSP parser: lists an image, finds the structure a field edit names, applies the edit |
| `run-lines.py` | Runs every `build` line of its cases in WSL and checks that each image holds the bytes its record claims; `--only ID,ID` for some |
| `read-images.py` | Lists every image of `run-lines.py` with Linux (one VM, several mount options), libarchive and xorriso, for comparison with the records |
| `run-areas-a.py`, `run-areas-b.py` | The same as `run-lines.py` for the other areas: a = volume, tree, joliet, session; b = file, zisofs, eltorito |
| `read-areas.py` | Reads the images of those two with Linux, libarchive and xorriso |
| `run-breaks.py` | Makes each route of the damage, guard and check cases on a copy of its base image and lists the result with the three readers; needs the images of the run scripts |
| `phase2.py`, `designlib.py`, `ops.py` | The plug-in of the build tools; the words a design is written with; source-tree steps that no plain tool does |
| `records.py`, `breaks.py`, `cases_*.py` | What each image holds: the image of a broken case by the edits of its record, the shared images of valid cases by tables |
| `make-designs.py` | `try` (makes each image on the host and holds it against the tally rules and the checks), `tables` (`rule-ok.tsv`), `plan`, `registry`, `readmes`, `list` |
| `isoread.py`, `isocheck.py`, `isoedit.py` | The right reader (lenient, exact values), the checks of the rules that broken cases break (under the cases' names), the editor by words |
| `against-linux.py` | After a build: the right reader against the stored views; `--write` puts what is right into `expect.tsv`, with the reason from `accept.tsv` |
| `wrongreaders.py`, `mistakes*.py` | Readers with one mistake each, against the expected answers: `SLUG...` prints, `--write` renews `proof-kinds.tsv`, `--proven` the rows of `expect.tsv`; `--show NAME` prints a mistake |
| `record-departures.py` | Holds every design against its record; `departures.tsv` settles what differs |

## Pitfalls

- A source tree's order on the host decides mkisofs's block numbers: name places by path (`ext=@/A.DAT`), never by number. xorriso orders by name.
- xorriso writes Rock Ridge unless `--norock` is given; a fresh image of its native mode already has a second descriptor set at sector 48.
- The source tree's access times are set above the clock, or reading the tree changes what Rock Ridge stores.
- The view of a plain tree is taken with `map=off`, and the plug-in takes `;1` and the final dot away; two objects may then have one path.
- After a change of `isoread.py` run, over all images: `against-linux.py --write`, `wrongreaders.py --write`, `expect.py`, `wrongreaders.py --proven`, `expect.py` again. A mistake that changes a line of the reader fails loudly when that line is gone.
- After a change of `tally_iso9660.py` make every tally again (`tally.py fixture`): `rematch` knows only the stored facts.
- A disc often holds two values for one field (a date, a name, a length). Look for the sentence that ranks them; without one the field is not compared.
- In `accept.tsv`, `text` is a part of a line that the build prints. It reaches a build through the design only: `try` again first.

- The standard counts byte positions from 1, the lists and records from 0.
- Joliet has no document of its own in the sources: it is Annex C of ECMA-119 since the 4th edition.
- Linux only reads this format, and a plain image file has no session table for it: without `sbsector=` it shows what the descriptors at sector 16 name.
- A disc can hold three name trees. A record says which one it is about (`rules.md` section 7).
- `genisoimage` and `mkisofs` have one origin, so their agreement is one program's.
- On Ubuntu `mkisofs` is a link to genisoimage, and its xorriso 1.5.6 lacks options of the pinned 1.5.8: `run-lines.py` refuses the first; use the builds under `/opt/corpus`.
- xorriso writes no RR entry, and it orders a record's entries PX, TF, NM; mkisofs writes RR, NM, PX, TF.
- Ubuntu's libarchive 3.7.2 reads dates differently from the pinned 3.8.12 (the 17-byte form, unset dates): give `read-images.py` a build of the pinned version.
- `bsdtar` shows an image that libarchive's ISO reader rejects as an empty archive with exit 0 (the zero system area reads as an empty tar): no entries there means refused.
- xorriso writes an El Torito load size of 4 also for the floppy forms, mkisofs pads an image with 150 blocks, and Ubuntu's makefs (20190105-3) marks the last section header 90 where the current source writes 91.
- xorriso does not end within a minute on a session chain that loops: give every reader a time limit.
- A form only an old writer release made is built by a field edit; `ledger.jsonl` names the release.
