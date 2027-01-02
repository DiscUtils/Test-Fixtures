---
name: corpus-vhd
description: What is special about the VHD and VHDX sets of the disk format conformance corpus - how their images are made, read by Windows and other readers, and finished. Use this when building, changing or rebuilding a vhd or vhdx fixture.
---

# VHD and VHDX sets
Rules of the two sets: `catalog/vhd/rules.md`, `catalog/vhdx/rules.md`. Both are built by the scripts here, in one work folder WORK (`.corpus-work/vhd/build`).

| Step | Command | What it does |
|---|---|---|
| 1 | `bases.py WORK/make WORK/open` | the writers' steps for Windows, and the disks of qemu-img and vhd-util (WSL) |
| 2 | `machine.ps1 -Phase make -Work WORK` | Windows Server 2025 makes its disks; the ones with a log that waits lose the machine's power |
| 3 | `build.py WORK` | the edits of `designs.py`, the finished files in WORK/out, the package for Windows |
| 4 | `machine.ps1 -Phase read -Work WORK`, `build.py WORK judge` | Windows opens each disk read-only and writable; its bytes against what was written |
| 5 | `readers.py WORK [only]` (in WSL) | qemu, libvhdi, 7-Zip, `vhd-util check` |
| 6 | `records.py WORK` | route, exact edits and expected answer into the records |
| 7 | `finish.py WORK` | store, sidecars, `readers.tsv`, `expect.tsv` |
| 8 | `mistakes.py [SLUG ...]` | the right reader of `diskread.py` gives the listing of each stored disk, and each case's wrong reader does not: `proof-kinds.tsv` |
| 9 | `expect.py images/<catalog>` | the manifests' answers, with `proven` from step 8 |
| - | `numbers_in_text.py WORK` | the numbers in the records' sentences that the finished files do not have, to be looked at |

- **`designs.py`** has every fixture: its cases, files, edit and what the disk holds. The expected content comes from there and never from a reader.
- **A new base** is an entry in `bases.py`. Windows makes every disk again in step 2, with new identifiers, so all images change; do steps 1 and 2 only when a base changes. `bases.py WORK/make WORK/open NAME ...` makes only these disks of qemu-img and vhd-util.
- **A few new disks for a finished set**, so that the others stay as they are: `bases.py WORK/make`, `machine.ps1 -Phase make -Only SLUG,... -Tag TAG`, `build.py WORK as TAG SLUG ...`, `machine.ps1 -Phase read -Tag TAG`, steps 5 and 6, `finish.py WORK SLUG ...`, steps 8 and 9 for these.
- **A full path** (`designs.FULL_PATH`, `bases.far`): the parent lies on another drive of the machine, so Windows writes no relative path. Its path there is the placeholder. Windows reads the disk at a second real path, and refuses it as stored.
- **A new case** gets its mistake in `mistakes.py` (`WRONG`, a switch of `diskread.py`). A mistake that gives an accepted answer means that the disk does not show the case: change the disk, or make the case a candidate.
- **A wrong checksum** stands over a field that changed, so that a reader that does not verify it shows something else.
- **`vhdlab/`** is the program that runs in the machine (virtdisk and raw reads). Publish it into WORK/publish.
- **The machine** is `corpus-server2025` only, under the locks that `machine.ps1` takes; it ends off, at its clean checkpoint. No image is ever attached to the host.
- **Split disks** (WORK/split): Virtual PC 2004 SP1 wrote one joined disk, we cut it into pieces, and Virtual PC read them. Windows does not know the form.
- **qemu reads no VHD child** and shows zeros for the parent's bytes; libvhdi and 7-Zip replay no log. Their rows say so and are no fault of the image.
