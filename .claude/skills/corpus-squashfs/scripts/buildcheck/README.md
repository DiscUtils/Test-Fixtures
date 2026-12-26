# buildcheck: do the catalog's build routes make what they claim?

One recipe per live route of `catalog/squashfs/cases.jsonl`. It runs the route with the pinned tools, parses the image
with `sqfs.py` (independent of the tools) and checks what the record states.

## Run

From the repository root, in PowerShell (opens no window):

    .claude/skills/corpus-squashfs/scripts/buildcheck/buildcheck.ps1 --feature DIRIDX
    ... --case SQUASHFS-DIRIDX-006          all its routes; SQUASHFS-DIRIDX-006:1 for one route
    ... --feature DIRIDX --list-missing     live routes without a recipe; runs nothing
    ... --report FILE.tsv --jobs 1          default report: .corpus-work/squashfs/buildcheck/<selection>.tsv

It prints one count line; the report has case, route, status, detail. Exit code 1 means a `recipe-error`.
Any number of copies may run at once: they share two machine-wide slots.

| Status | Meaning |
| --- | --- |
| `made` | every check held (read the `note`, `unchecked`, `parser` and `deviation` parts of the detail) |
| `not-made` | the tool refused, or a check failed: a finding about the record |
| `not-checkable` | needs `another OS`, `kernel mount`, `huge size` or `special tool build` |
| `recipe-error` | the recipe crashed, checks nothing, ran out of time, or does not use what the record names: fix the recipe |

## Write a recipe

Feature `SQUASHFS-DIRIDX` lives in `recipes/diridx.py`; only that file may register its cases. `recipes/ipc.py` is the
short example, `recipes/diridx.py` the long one.

```python
from buildcheck import route, not_checkable

@route('SQUASHFS-DIRIDX-002', 0)                    # case, index in the record's `build` list
def absent_index(ctx):
    for i in range(257):
        ctx.node(f'src/f{i:029d}', 'fifo')          # sources, relative to the route's fresh folder
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI', '-noD', '-noF', '-noX')
    img = ctx.image()                               # parses out.sqfs
    ctx.check('root stream offset', 5140, img.root.soff)        # label, expected (the record), actual (the image)
    img = ctx.edit(img, 0, img.root, 0)             # the record's edit 0 on the root inode, new value 0
    ctx.check('i_count', 0, img.root.i_count)
    ctx.check('entries', 257, len(img.dir(img.root).entries))
    ctx.unchecked('ls on a mount')

not_checkable('SQUASHFS-X-001', 0, 'huge size', 'needs a 2 TiB image')      # form only; a real, live route goes here
```

### Rules

1. Follow the record literally: its options and its `how`. Do not repair it. If it is wrong, the result must be `not-made`.
2. `expected` is the number in the record, never one you computed or saw in the image. Check every field, count, offset
   and size in `scenario`, `how`, `layout` and `expected`; a claim that only a mount can show goes to `ctx.unchecked`.
3. A value the `how` leaves free: choose one and say so with `ctx.choice`.
4. Run each value of `variants` in its own `with ctx.variant('value'):` (each has its own fresh folder).
5. Before you accept a `not-made`, make sure the recipe is not at fault. Never edit the catalog from here.
6. `ctx.deviation(text)` switches off the guard that compares the run with the record's options, `requires`, `excludes`
   and edit values. Use it only when the record cannot be followed as written, and say why.
7. Keep images small. No loop mounts, no downloads, nothing written under `/opt/corpus`, no absolute paths.

### Context

| Call | Does |
| --- | --- |
| `check(label, expected, actual)`, `expect(label, condition, detail)` | record a failure and go on |
| `need(label, expected, actual)`, `fail(text)` | record a failure and stop the route |
| `mkdir file sparse symlink hardlink node attrs` | make sources; all but `hardlink` take `mode uid gid mtime xattrs={name: value}` |
| `random(n, seed)`, `text(n, seed)` | incompressible and compressible bytes, the same on every run |
| `member(name, type, ...)`, `tar(rel, members, format)` | a tar archive; pass it with `run(..., stdin='in.tar')` |
| `run(tool, *args, stdin=, ok=(0,), timeout=300, cwd=, env=)` | result `.rc .out .err .text .tail`; another exit code is `not-made` unless in `ok` (`ok=None`: any) |
| `image(rel='out.sqfs', offset=0)` | the parsed image, see the docstrings of `sqfs.py` |
| `edit(img, k, rec, value, at=0)` | apply edit `k` (offset and size from the record) to structure `rec`; returns the image parsed again |
| `insert(img, k, pos, data)` | the same for an edit that inserts bytes |
| `base(case, index=0)` | the image of another case's recipe, for an edit whose `base` is a case ID |
| `record`, `route` | the case and its build route, as in the catalog |

Tools: `mksquashfs sqfstar unsquashfs sqfscat` (4.7.5), `mksquashfs@4.0`, `mksquashfs@4.1`, `gensquashfs tar2sqfs
rdsquashfs sqfs2tar sqfsdiff` (tools-ng 1.3.2); from the system only `tar setfacl setfattr gcc`. `python3 sqfs.py IMAGE [offset]` dumps an image.

### Watch out

- `soff` is an offset in the uncompressed stream, `pos` a byte of the image. `lpos` is relative to a listing. An edit in a
  compressed block is `not-made`: the base needs `-noI` and so on.
- Structures from before an edit are stale: look them up again in the image that `edit` returns.
- The parser does not raise on damage: see `img.errors` and a listing's `.error`. A failed `lookup` does raise.
- `kernel_lookup` and `kernel_resume` model the kernel's code. They are not a mount, so add `ctx.unchecked`.
- A record may `require` an option that is a default (`-exports`). Pass it only if the route's options or `how` do; otherwise
  say `ctx.deviation('-exports is the default')`.
- mksquashfs sees one CPU. Sources are on tmpfs; their mtime is 1000000000 unless given, but a directory's is the time it was
  last changed: set it with `ctx.attrs(rel, mtime=...)` after its children.
- tools-ng defaults to xz and packs `-D` trees without xattrs (`-x`) and with mtime 0 (`-k` keeps it); owners are kept.
- `unsquashfs` 4.7.5 refuses every lz4 image of tools-ng ("failed to read id table block"); `rdsquashfs` and `sqfs.py` read
  them. The note on such an image is not a recipe fault.

## Mount check: what Linux 7.3 does with each image

`mountcheck` mounts the images with the reference reader and compares with `expected.reader`. Images are mounted in the
corpus VM only (`vm-run.sh --kernel 7.3-all`), never on the host kernel.

    .claude/skills/corpus-squashfs/scripts/buildcheck/mountcheck.ps1                     every route (builds, then mounts)
    ... --feature DIR     or --case SQUASHFS-DIR-042                                    as buildcheck
    ... --images FOLDER                                                                 images you already have
    ... --out DIR --batch 300 --timeout 90                                              default out: .corpus-work/squashfs/mountcheck

SQUASHFS-DIRIDX-010 and SQUASHFS-DIRIDX-017 (65535 and 65539 names in one directory) take about 10 minutes each: run them with `--timeout 3600`.
With the default they show as `hang`.

`--images` takes a folder with `manifest.jsonl`, one object per image: `key` (the ID), `file`, and optionally `record`
(a case or invariant ID, for the expectation), `route`, `variant`, `offset` (where the image starts), `primary`,
`status`, `probe` (extra paths to look up). Without a manifest every file is an image and its name without extension is both ID and record.

A built image is mounted at offset 0 unless its record has the reader parameter `mount: offset=N`; an image of your own
at the manifest's `offset`. An `out.sqfs` the recipe removed again (a streamed image)
is kept as `...out.sqfs.written` and is the route's primary image. A buildcheck report saved as `build.tsv` in that folder adds `not-run` rows for the routes that left no image.

To build images only: `buildcheck.ps1 ... --keep DIR` (a WSL folder) leaves each route's images and the manifest there. A
route's `primary` image (per variant) is the one edited last, else `out.sqfs`, else the one opened last; the others are
bases and controls: they are mounted too and named in the evidence only when they do not read as valid.

Output:
- `results/<key>.jsonl`: line 1 the image (mount exit and errno, dmesg, statfs, errors, class), then one line per path
  (stat, listing with `d_ino` and `d_type`, link target, xattrs, sha256 or errno).
- `routes.tsv`: record, route, observed, expected, verdict, evidence. A run replaces only the rows of its own routes.

| Observed | Meaning |
| --- | --- |
| `refuses` | the mount fails |
| `error-on-access` | mounted; readdir, lstat, open, read, readlink or an xattr call failed on a listed name |
| `warn-continue` | no errno, but the kernel logged something |
| `reads-as-valid` | no errno and a clean log |
| `hang`, `vm-died` | the image stopped its process or the VM; the rest run in a new boot |
| `harness-fault` | the guest script failed on the image |

Verdicts: `agree`, `differ`, `observed` (expected is `unobserved`), `no-expectation`, `form-<status>` (buildcheck did not
say `made`, so the observation says nothing about the record), `other-kernel` (the record needs a kconfig option off that
7.3-all has on), `not-run` (no image).

`DIFF` in the evidence compares the mount with what `sqfs.py` reads from the same image (names, type, mode, owner, size,
mtime, nlink, inode number, rdev, link target, content, xattrs). It is only made when the parser reports no error, and it
does not change the class: read it. Names the parser has and `readdir` does not show are also looked up by name, and xattrs `listxattr` does not show
are asked for with `getxattr`.
