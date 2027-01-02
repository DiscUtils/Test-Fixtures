---
name: corpus-refs
description: The ReFS catalog's own scripts and guidance for the disk format conformance corpus, whose reference reader is Windows Server 2025 - the machine jobs that write and judge volumes, the job language, our lister and its wrong readers, and the three outside readers. Use it with corpus-pipeline, corpus-discover or corpus-build whenever the format is ReFS.
---

# ReFS: the catalog's scripts and guidance

The shared skills say what to do for any format; this skill holds what is ReFS's own. The catalog is `catalog/refs/`; its `rules.md` has the scope, what counts as valid,
the writers and the view keys.

## What is different here

- **The reference reader is Windows Server 2025**, which also writes 3.14 and 1.2. Server 2016, 2019 and 2022 write 3.1, 3.4 and 3.7. They also read
  the disks that they wrote (`machine/older/read.sh`), for information only: Server 2025 is the one truth reader, and an older server never decides an answer.
- **The right answer of a valid disk is what its job wrote.** `jobmodel.py` works it out from the job file alone; `confirm.py` compares Windows and the outside readers with it.
- **A volume that was not closed is read on a writable throwaway child.** Read-only, Windows lists the state before the log without a word. Bytes that were written behind the
  last checkpoint and not flushed never reach the disk: the replayed file has its size and zeros, and the model says so. Flush what a case is about.
- **A volume of 3.1 to 3.7 is upgraded by any writable mount**, and read-only Server 2025 refuses 3.1, lists the
  folders of 3.4 but opens no file (`ERROR_FILE_NOT_FOUND`), and reads 3.7 in full. The files of 3.1 and 3.4 come from an upgraded child; `observe.py` takes the volume's line of 3.4
  from the read-only mount, and for 3.1 the version from the stored disk, without what the upgrade changed. The image itself is never mounted for writing.
- **A volume of 1.2 comes last in a call of `-Build`**: the machine often does not let go of its disk, and the next volume hangs until the time limit.
- **After a volume that it refuses, Windows refuses sound volumes too** until it is started again. `refs.ps1` takes a refusal only from a machine that was started for that disk.
- **No outside program replays the log.** What they read after Windows' replay (`after.img`) confirms the files, not the replay.
- Packing needs containers that are cold: nothing may be written or deleted in them for a while, and only containers behind the first ones are taken. Check with
  `.corpus-work/refs/gaps-in-packed.py` which files lie in packed containers before a disk is used.
- No reverse engineering of Windows files. ldy985's disks are for comparison only.

## From a case to a fixture

1. A job in `catalog/refs/jobs/` and a design in `catalog/refs/designs/`: `closed` (writer, job, log, image) and `server` (size, sector, options of format, `label` if it is not CORPUS, `end`), or
   `base_fixture` and edits by `edit.py`. Keys of our own: `read` (`ro` or `child`: which answer counts), `refuses`, `after` (the child's volume is kept), `without` (what the lost
   end of the log would have made), `server.machine` and `server.then` (an older server writes the volume or its first part).
2. Write: `machine/refs.ps1 -Build SLUG,...` (PowerShell 7), or `machine/older/write.sh SLUG...` for an older server.
3. `scripts/host.sh build`, then `stage` (WSL, root). A broken disk is made here, from its finished base.
4. Read: `machine/refs.ps1 -Read SLUG,...` and `scripts/outside.sh SLUG...`.
5. `scripts/confirm.py SLUG...` must show no difference for Windows on a valid disk. Then `scripts/host.sh regen SLUG...`, `confirm.py --write`, `mistakes.py SLUG...`.
6. A disk of an older server: `machine/older/read.sh VERSION SLUG...` (WSL, root) lets that server list it; `confirm.py SLUG` compares the listing with what was written, and
   `confirm.py --old-new SLUG...` with that of Server 2025, key by key. New differences go into the README, and no answer changes for them.
7. `scripts/storedview.py --store DIR SLUG...` (WSL, root) must end with no difference: the listing gives the stored disk, not what the mount made of it (version, clusters, free count, times of
   the root, names). Right differences stand in `catalog/refs/stored-view-ok.tsv`, each with its reason. For a volume that was not closed, `--replayed` compares with the volume after the replay.

## The job language

One step a line; `#` starts a comment, `---` the part behind the last checkpoint (or the part of the second machine). Paths start with `/`; `\uXXXX` is one UTF-16 unit; numbers may
end in K, M, G. `may` in front: the step may fail. Content comes from the shared generator, with the path as its identity.

| Step | What it does |
|---|---|
| `mkdir P`, `folders P N PREFIX`, `many P N PREFIX [SUFFIX]`, `unmany P PREFIX SUFFIX FROM TO STEP` | a folder; N folders; N small files; some of them deleted |
| `put P AT LENGTH [IDENTITY [AT]]`, `put1 ...`, `text P TEXT` | content that packs well; content that does not; a text. `P:NAME` is a named stream |
| `zeros P LENGTH` | written zeros, in pieces of 16 MiB: takes room and leaves the image small |
| `size P N`, `alloc P N`, `sparse P`, `zero P FROM TO` | the length; the reserved length; the sparse mark; a range given back |
| `weave P Q ROUNDS CHUNK`, `comb P ROUNDS CHUNK STEP` | two files in turn; a sparse file with a chunk at every step: many runs |
| `clone P Q FROM TO LENGTH`, `snapshot P NAME`, `integrity P on [noenforce]` | shared clusters; a stream snapshot; checksums on the data, which do not stop the reading with `noenforce` |
| `delete P`, `move P Q`, `link NEW OLD`, `links P N PREFIX FROM [SUFFIX]` (a second name in P for each of the N files in FROM), `symlink P TARGET [dir]`, `junction P TARGET`, `reparse P TAG GUID DATA` | |
| `ea P NAME HEX [need]`, `times P CREATED ACCESSED WRITTEN CHANGED`, `sddl P TEXT`, `casesens P [off]`, `attr P BITS`, `label /TEXT`, `streams P N PREFIX LENGTH` | |
| `opens P Q` | checks that the name P, in another case, leads to Q |
| `sync`, `flush P`, `wait S`, `close`, `format OPTIONS`, `refsutil ...` | the whole volume; one file; seconds; dismount and mount again; the volume made anew over the old one; the tool, `{T}` is the volume |
| `hot P S`, `compress FORMAT UNIT P MIB`, `churn P S [ROUNDS]` | a file written again and again; passes until so much is packed; many log records |

## Scripts (`scripts/`)

| Script | What it does |
|---|---|
| `plugin.py`, `phase2.py`, `observe.py` | The plug-ins of the catalog tools and the engine; the view comes from the server's read |
| `host.sh`, `stage.py`, `purpose.py` | The Linux steps of a fixture; the image as a disk for Windows; the text of its readme |
| `edit.py` | The byte edits of the broken disks, with the checksums made right above them |
| `rawrefs.py`, `rawlog.py` | The structures and the log records: what the tally and the edits stand on. Ours, never a witness |
| `jobmodel.py`, `confirm.py` | What a job leaves on the volume; the comparison with every reader, `readers.tsv` |
| `filereader.py`, `mistakes.py` | Our lister with one switch per mistake; whether each image shows the mistake of its case, `proof-kinds.tsv`. A new case gets a line in `WRONG` |
| `outside.sh`, `readers/` | linux-refs, OpenReFS and forefst, pinned by commit, built and run in a throwaway guest without a network |

The tally of a volume is `tools/corpus/common/tally_refs.py`. The older servers are run by `.corpus-work/refs/servers/server.py`.
