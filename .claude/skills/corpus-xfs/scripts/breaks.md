# Break files: `catalog/xfs/breaks/<invariant ID>-<n>.json`

One file per break of an invariant; `n` is the index in the record's `break`. Phase 1 runs it with `run-break.py`; Phase 2 builds the
failure image from the same file, with that script's own `edit()`. So a break is written once, as an edit that has been run.

The file is one `run-break.py` experiment with its base inline, plus the result to expect:

```json
{"id": "XFS-INV-INODE-013-0",
 "base": {"mkfs": "-i nrext64=0 -l size=64m", "size": "300m", "steps": "echo hello >f", "end": "umount"},
 "edits": [{"ed": "I('/f').w(24, 8, 1)"}],
 "mount": "ro",
 "expected": {"reader": "error-on-access", "checker": "fix-no-loss"}}
```

The keys are those in the header of `run-break.py`. Narrower than what the script itself accepts:

- **`steps`**: `mkdir`, `touch`, `echo TEXT >f`, `:>f`, `ln`, `mv`, `rm`, `chmod`, `chown`, `truncate`, `setfattr`, `setfacl`, `mknod`,
  `fallocate`, `xfs_io`, `xfs_quota`, `sync`, `cp --reflink=always`, and `for` loops over a list or `seq`. No pipes, `$(...)`,
  `$((...))`, `while` or helper scripts.
- **A saved word of the log** that a reader shows is named by its text (`{"word": TEXT, ...}`), never by its place.
- **Edits name files by path**, never by inode or block number: Phase 2 creates a folder of its own first, and the numbers move.
- **No `sh` edits.** Structures are changed with `ed` statements (`ed.py`, header) or `db`; log items with the item edits.
- **Base** as small as the break allows, with the log size named.
- **Order.** Element 0 of `break` is the one whose effect a reader can best get wrong: Phase 2 builds one image per invariant first.
- **A break that needs more than this** is written anyway, with `"needs": "what the format lacks"`.

`make-designs.py check-break FILE...` (Phase 2's script) says whether a file can be built. Check a few of a new kind before writing many.

`index.tsv` in the same folder has one line per file: `ID, element, choice, reader, checker, needs`. `choice` is `first` (exactly one per invariant, always element 0),
`different: why` (another failure that is worth an image of its own) or `same`. The words are those of the record. `needs` says what the format or the machine lacks, or `NOT SHOWN` when the run
showed no effect that tells a wrong reader from a right one.
